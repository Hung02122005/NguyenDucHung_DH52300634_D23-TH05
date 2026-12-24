from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import duckdb

# Bố cục dự án:
#   app/           giao diện + lõi (file này) + dashboard
#   input/         bản trích CSV (chỉ đọc)
#   dbt_pipeline/  dự án dbt (models, tests, macros, cấu hình)
#   output/        kho_du_lieu/ (file DuckDB) + lan_chay/ (kết quả từng lần chạy)
GOC = Path(__file__).resolve().parent.parent
APP = GOC / "app"
DU_AN = GOC / "dbt_pipeline"
SEEDS = GOC / "input"
DB = GOC / "output" / "kho_du_lieu" / "kho_kiem_dinh.duckdb"
SCHEMAS = ("raw", "staging", "intermediate", "core", "audit")

# Tệp input bắt buộc: tên -> (vai trò, cột bắt buộc)
TEP_BAT_BUOC = {
    "nguoi_hoc_nam.csv": ("bản trích", ["ma_nguoi_hoc_bam", "ma_nganh", "ma_ctdt", "nam_hoc",
                                        "khoa_tuyen", "gioi_tinh", "trang_thai"]),
    "can_bo_nam.csv": ("bản trích", ["ma_can_bo_bam", "ma_don_vi", "hoc_vi", "chuc_danh",
                                     "nam_hoc"]),
    "dm_don_vi.csv": ("bản trích", ["ma_don_vi", "ten"]),
    "dm_nganh.csv": ("bản trích", ["ma_nganh", "ten", "ma_don_vi"]),
    "dm_chuong_trinh.csv": ("bản trích", ["ma_ctdt", "ma_nganh", "nam_ap_dung", "so_nam_chuan"]),
    "dm_nam_hoc.csv": ("bản trích", ["nam_hoc", "bat_dau", "ket_thuc"]),
    "metric_definitions.csv": ("định nghĩa chỉ số", ["ma", "ten", "cong_thuc", "cot_nguon",
                                                     "don_vi_tinh"]),
    "dap_an_chi_so.csv": ("đáp án kiểm thử", ["ma_chi_so", "nam_hoc_hoac_khoa", "chieu",
                                              "gia_tri"]),
}
COT_NHAY_CAM = ("ho_ten", "hoten", "ho_va_ten", "email", "sdt", "dien_thoai",
                "phone", "cccd", "cmnd", "dinh_danh", "ngay_sinh")

BANG_CORE = ["dim_don_vi", "dim_nganh", "dim_chuong_trinh", "dim_nam_hoc", "dim_nguoi_hoc",
             "fct_nguoi_hoc_nam", "fct_can_bo_nam", "dim_chi_so", "fct_chi_so"]
# FR-01: năm thực thể bắt buộc -> bảng
THUC_THE_BAT_BUOC = {"Người học": "dim_nguoi_hoc", "Ngành": "dim_nganh",
                     "Chương trình": "dim_chuong_trinh", "Năm học": "dim_nam_hoc",
                     "Đơn vị": "dim_don_vi"}
TEST_FR06 = ("test_loi_khoa_dung_3_dong", "test_dong_loi_khong_vao_fct",
             "test_bao_toan_so_dong", "test_loi_khong_vao_chi_so", "loi_khoa")
TEST_FR07 = ("test_so_chi_so_8_12", "chi_so")
# FR-02: bảng bản trích -> module HEMIS (sql_pg: nguoi_hoc, nganh_dao_tao, chuong_trinh_dao_tao, can_bo)
MODULE = {
    "nguoi_hoc_nam": "Người học (nguoi_hoc)",
    "dm_nganh": "Ngành đào tạo (nganh_dao_tao)",
    "dm_chuong_trinh": "Chương trình đào tạo (chuong_trinh_dao_tao)",
    "can_bo_nam": "Cán bộ (can_bo)",
    "dm_don_vi": "Danh mục đơn vị (dùng chung)",
    "dm_nam_hoc": "Danh mục năm học (dùng chung)",
    "metric_definitions": "Định nghĩa chỉ số (nhóm khai báo)",
}

Log = Callable[[str], None]


@dataclass
class KetQua:
    ma: str
    ten: str
    dat: bool = False
    tom_tat: list[str] = field(default_factory=list)
    thu_muc: Path | None = None
    # dữ liệu bảng để GUI hiển thị
    bang_loi: list[dict] = field(default_factory=list)
    so_sanh: list[dict] = field(default_factory=list)
    so_dong: list[dict] = field(default_factory=list)
    chi_tiet: list[dict] = field(default_factory=list)


@dataclass
class LanDung:
    """Kết quả một lần `dbt build` dùng chung cho các yêu cầu."""
    rc: int
    tests: list[dict]
    trang_thai: dict[str, tuple[int, str]]
    log: Path


# ----------------------------------------------------------------- input

def kiem_tra_input(thu_muc: Path) -> tuple[bool, list[dict]]:
    """Kiểm tra thư mục input: đủ tệp, đủ cột, không có cột nhạy cảm (FR-03)."""
    dong, ok = [], True
    for ten, (vai_tro, cot_can) in TEP_BAT_BUOC.items():
        p = thu_muc / ten
        if not p.exists():
            dong.append({"tep": ten, "vai_tro": vai_tro, "trang_thai": "THIẾU TỆP", "so_dong": ""})
            ok = False
            continue
        with p.open(encoding="utf-8-sig", newline="") as f:
            r = csv.reader(f)
            header = [c.strip().lower() for c in next(r, [])]
            n = sum(1 for _ in r)
        thieu = [c for c in cot_can if c not in header]
        nhay_cam = [c for c in header if any(k in c for k in COT_NHAY_CAM)]
        if thieu:
            tt, ok = "thiếu cột: " + ", ".join(thieu), False
        elif nhay_cam:
            tt, ok = "cột nhạy cảm: " + ", ".join(nhay_cam), False
        else:
            tt = "OK"
        dong.append({"tep": ten, "vai_tro": vai_tro, "trang_thai": tt, "so_dong": n})
    return ok, dong


SEEDS_LAM_VIEC = DU_AN / "seeds"   # bản sao cho dbt; chỉ app ghi vào đây


def chuan_bi_input(thu_muc: Path, log: Log) -> Path:
    """Chép input vào dbt_pipeline/seeds/ (bản sao làm việc).

    Thư mục input người dùng chọn (kể cả input/ của dự án) chỉ được ĐỌC.
    """
    SEEDS_LAM_VIEC.mkdir(parents=True, exist_ok=True)
    for cu in SEEDS_LAM_VIEC.glob("*.csv"):
        cu.unlink()
    for t in TEP_BAT_BUOC:
        shutil.copyfile(thu_muc / t, SEEDS_LAM_VIEC / t)
        log(f"  {t}  ←  {thu_muc}")
    return SEEDS_LAM_VIEC


# ----------------------------------------------------------------- dbt

def tim_dbt() -> Path:
    ung_vien = [
        Path(sys.executable).with_name("dbt.exe"),
        Path(sys.executable).with_name("dbt"),
        Path.home() / ".venvs" / "kho_kiem_dinh" / "Scripts" / "dbt.exe",
    ]
    for p in ung_vien:
        if p.exists():
            return p
    w = shutil.which("dbt")
    if w:
        return Path(w)
    raise FileNotFoundError(
        "Không tìm thấy dbt. Cài bằng: python -m venv %USERPROFILE%\\.venvs\\kho_kiem_dinh "
        "rồi %USERPROFILE%\\.venvs\\kho_kiem_dinh\\Scripts\\pip install dbt-duckdb")


def chay_dbt_build(log: Log, tep_log: Path | None = None) -> int:
    """Chạy `dbt build` (seed + run + test), stream từng dòng ra log.

    Truyền KHO_DUCKDB_PATH = DB để pipeline ghi đúng file mà dashboard đọc (FR-09).
    """
    lenh = [str(tim_dbt()), "build", "--profiles-dir", str(DU_AN),
            "--project-dir", str(DU_AN), "--no-use-colors"]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
           "KHO_DUCKDB_PATH": str(DB)}
    co = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    DB.parent.mkdir(parents=True, exist_ok=True)  # DuckDB không tự tạo thư mục
    log("$ dbt build")
    p = subprocess.Popen(lenh, cwd=DU_AN, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", creationflags=co)
    f = None
    if tep_log:
        tep_log.parent.mkdir(parents=True, exist_ok=True)
        f = tep_log.open("w", encoding="utf-8")
    try:
        assert p.stdout is not None
        for dong in p.stdout:
            dong = dong.rstrip()
            log(dong)
            if f:
                f.write(dong + "\n")
    finally:
        rc = p.wait()
        if f:
            f.close()
    return rc


def doc_ket_qua_test() -> list[dict]:
    p = DU_AN / "target" / "run_results.json"
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    kq = []
    for r in data.get("results", []):
        uid = r["unique_id"]
        if not uid.startswith("test."):
            continue
        kq.append({"test": uid.split(".")[2], "trang_thai": r["status"],
                   "so_dong_vi_pham": r.get("failures") or 0, "uid": uid})
    return sorted(kq, key=lambda x: x["test"])


def bo_uid(tests: list[dict]) -> list[dict]:
    return [{k: v for k, v in t.items() if k != "uid"} for t in tests]


def doc_manifest() -> dict:
    p = DU_AN / "target" / "manifest.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"nodes": {}}


def dung_kho(tep_log: Path, log: Log) -> LanDung:
    rc = chay_dbt_build(log, tep_log)
    tests = doc_ket_qua_test()
    tt = chup_trang_thai() if DB.exists() else {}
    return LanDung(rc, tests, tt, tep_log)


# ----------------------------------------------------------------- kho

def ket_noi():
    """Kết nối CHỈ ĐỌC tới kho (dùng cho báo cáo và dashboard)."""
    return duckdb.connect(str(DB), read_only=True)


def chup_trang_thai() -> dict[str, tuple[int, str]]:
    """{schema.bang: (số dòng, md5 nội dung đã sắp xếp)} cho mọi bảng của kho."""
    con = ket_noi()
    try:
        bangs = con.execute(
            "select table_schema, table_name from information_schema.tables "
            "where list_contains(?, table_schema) order by 1, 2", [list(SCHEMAS)]).fetchall()
        kq = {}
        for sch, ten in bangs:
            q = f'"{sch}"."{ten}"'
            n = con.execute(f"select count(*) from {q}").fetchone()[0]
            h = con.execute(
                f"select md5(coalesce(string_agg(r, chr(10) order by r), '')) "
                f"from (select cast(t as varchar) as r from {q} t)").fetchone()[0]
            kq[f"{sch}.{ten}"] = (n, h)
        return kq
    finally:
        con.close()


def truy_van(sql: str, tham_so=None) -> tuple[list[str], list[tuple]]:
    con = ket_noi()
    try:
        cur = con.execute(sql, tham_so) if tham_so is not None else con.execute(sql)
        return [d[0] for d in cur.description], cur.fetchall()
    finally:
        con.close()


def truy_van_dict(sql: str, tham_so=None) -> list[dict]:
    cot, dong = truy_van(sql, tham_so)
    return [dict(zip(cot, d)) for d in dong]


def ghi_csv(path: Path, cot: list[str], dong: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig để Excel hiển thị đúng tiếng Việt
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cot)
        for d in dong:
            w.writerow([d.get(c, "") for c in cot] if isinstance(d, dict) else list(d))


def ghi_csv_dict(path: Path, dong: list[dict]) -> None:
    ghi_csv(path, list(dong[0].keys()) if dong else ["(trống)"], dong)


def xuat_bang(schema_bang: str, path: Path) -> int:
    cot, dong = truy_van(f"select * from {schema_bang} order by all")
    ghi_csv(path, cot, dong)
    return len(dong)


def doc_bang_loi() -> list[dict]:
    return truy_van_dict("select bang_nguon, khoa_nguon, ma_nganh, ma_ctdt, nam_hoc, ly_do "
                         "from audit.loi_khoa order by khoa_nguon")


def doi_soat_so_dong() -> list[dict]:
    """Số dòng nguồn = số dòng fact + số dòng lỗi, theo từng bảng nguồn."""
    _, dong = truy_van("""
        select 'nguoi_hoc_nam',
               (select count(*) from raw.nguoi_hoc_nam),
               (select count(*) from core.fct_nguoi_hoc_nam),
               (select count(*) from audit.loi_khoa where bang_nguon = 'nguoi_hoc_nam')
        union all
        select 'can_bo_nam',
               (select count(*) from raw.can_bo_nam),
               (select count(*) from core.fct_can_bo_nam),
               (select count(*) from audit.loi_khoa where bang_nguon = 'can_bo_nam')""")
    return [{"bang_nguon": b, "so_dong_nguon": n, "so_dong_fct": f, "so_dong_loi": l,
             "khop": "ĐẠT" if n == f + l else "LỖI"} for b, n, f, l in dong]


def ghi_bao_cao(path: Path, tieu_de: str, dat: bool, muc: list[tuple[str, list[str]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(f"# {tieu_de}\n\n")
        f.write(f"- Thời điểm: {dt.datetime.now():%Y-%m-%d %H:%M:%S}\n")
        f.write(f"- Kết luận: **{'ĐẠT' if dat else 'KHÔNG ĐẠT'}**\n\n")
        for ten, dong in muc:
            f.write(f"## {ten}\n\n")
            f.write("\n".join(dong) + "\n\n")


def bang_md(cot: list[str], dong: list[dict]) -> list[str]:
    out = ["| " + " | ".join(cot) + " |", "|" + "---|" * len(cot)]
    for d in dong:
        out.append("| " + " | ".join(str(v).replace("|", "/") for v in d.values()) + " |")
    return out


def tests_loc(tests: list[dict], khoa: tuple[str, ...]) -> list[dict]:
    return [t for t in tests if any(k in t["test"] for k in khoa)]


def tests_dat(tests: list[dict]) -> bool:
    return bool(tests) and all(t["trang_thai"] == "pass" for t in tests)


# ----------------------------------------------------------------- mô hình (FR-01, FR-02)

def mo_hinh() -> tuple[dict[str, dict], list[dict]]:
    """Đọc mô hình từ manifest dbt + kho.

    Trả về (bảng, quan_he):
      bảng[ten] = {schema, thuc_the, khoa_chinh, mo_ta, cot: [{cot, kieu, nguon}]}
      quan_he   = [{tu_bang, tu_cot, den_bang, den_cot, trang_thai}]
    """
    m = doc_manifest()
    rr = {t["uid"]: t["trang_thai"] for t in doc_ket_qua_test()}
    cot_kho: dict[str, list[tuple[str, str]]] = {}
    if DB.exists():
        _, dong = truy_van("select table_name, column_name, data_type "
                           "from information_schema.columns "
                           "where table_schema in ('core', 'audit') "
                           "order by table_name, ordinal_position")
        for t, c, k in dong:
            cot_kho.setdefault(t, []).append((c, k))

    bang: dict[str, dict] = {}
    for node in m["nodes"].values():
        if node.get("resource_type") != "model":
            continue
        cfg = node.get("config", {})
        if cfg.get("schema") not in ("core", "audit"):
            continue
        meta = cfg.get("meta", {}) or node.get("meta", {})
        ten = node["name"]

        def nguon_cot(c: str) -> str:
            col = node.get("columns", {}).get(c, {})
            return ((col.get("meta") or {}).get("nguon")
                    or ((col.get("config") or {}).get("meta") or {}).get("nguon") or "")

        bang[ten] = {
            "schema": cfg.get("schema"),
            "thuc_the": meta.get("thuc_the", ten),
            "khoa_chinh": meta.get("khoa_chinh", []),
            "mo_ta": (node.get("description") or "").strip(),
            "cot": [{"cot": c, "kieu": k, "nguon": nguon_cot(c)} for c, k in cot_kho.get(ten, [])],
        }

    quan_he = []
    for uid, node in m["nodes"].items():
        tm = node.get("test_metadata") or {}
        if tm.get("name") != "relationships":
            continue
        kw = dict(tm.get("kwargs", {}))
        kw.update(kw.get("arguments") or {})
        den = re.search(r"ref\(['\"]([^'\"]+)['\"]\)", str(kw.get("to", "")))
        tu = (node.get("attached_node") or "").split(".")[-1]
        quan_he.append({"tu_bang": tu, "tu_cot": kw.get("column_name", ""),
                        "den_bang": den.group(1) if den else "", "den_cot": kw.get("field", ""),
                        "trang_thai": rr.get(uid, "chưa chạy")})
    quan_he.sort(key=lambda r: (r["tu_bang"], r["tu_cot"]))
    return bang, quan_he


# Vị trí các hộp trong sơ đồ (x, y)
VI_TRI = {
    "dim_don_vi": (30, 30), "dim_nganh": (380, 30), "dim_chuong_trinh": (730, 30),
    "dim_nam_hoc": (30, 330), "fct_nguoi_hoc_nam": (380, 300), "dim_nguoi_hoc": (730, 330),
    "fct_can_bo_nam": (30, 600), "loi_khoa": (380, 640), "dim_chi_so": (1080, 30),
    "fct_chi_so": (1080, 300),
}


def ve_so_do_svg(bang: dict[str, dict], quan_he: list[dict], path: Path) -> None:
    """Vẽ sơ đồ thực thể – khóa nối (FR-01) ra SVG mở được bằng trình duyệt."""
    W, DONG, DAU = 310, 20, 30
    vt, hop = {}, []
    du = 0
    for ten in bang:
        if ten in VI_TRI:
            vt[ten] = VI_TRI[ten]
        else:
            vt[ten] = (1080, 600 + du)
            du += 280
    fk = {(q["tu_bang"], q["tu_cot"]): q["den_bang"] for q in quan_he}

    def y_cot(ten: str, cot: str) -> float:
        x, y = vt[ten]
        ds = [c["cot"] for c in bang[ten]["cot"]]
        i = ds.index(cot) if cot in ds else 0
        return y + DAU + i * DONG + DONG / 2

    cao_max = 0
    for ten, b in bang.items():
        x, y = vt[ten]
        h = DAU + DONG * max(1, len(b["cot"])) + 6
        cao_max = max(cao_max, y + h)
        mau = "#e8f0fe" if ten.startswith("dim") else "#fef7e0" if ten.startswith("fct") else "#fce8e6"
        hop.append(f'<rect x="{x}" y="{y}" width="{W}" height="{h}" rx="6" fill="#fff" '
                   f'stroke="#5f6368"/>')
        hop.append(f'<rect x="{x}" y="{y}" width="{W}" height="{DAU - 4}" rx="6" fill="{mau}" '
                   f'stroke="#5f6368"/>')
        hop.append(f'<text x="{x + 8}" y="{y + 18}" font-weight="bold">{b["schema"]}.{ten}'
                   f'</text>')
        hop.append(f'<text x="{x + W - 8}" y="{y + 18}" text-anchor="end" fill="#5f6368" '
                   f'font-size="11">{b["thuc_the"]}</text>')
        for i, c in enumerate(b["cot"]):
            cy = y + DAU + i * DONG + 14
            nhan = []
            if c["cot"] in b["khoa_chinh"]:
                nhan.append("PK")
            if (ten, c["cot"]) in fk:
                nhan.append("FK")
            dam = ' font-weight="bold"' if "PK" in nhan else ""
            hop.append(f'<text x="{x + 8}" y="{cy}"{dam}>{c["cot"]}</text>')
            if nhan:
                hop.append(f'<text x="{x + W - 8}" y="{cy}" text-anchor="end" fill="#1a73e8" '
                           f'font-size="11">{" ".join(nhan)}</text>')

    duong = []
    for q in quan_he:
        if q["tu_bang"] not in vt or q["den_bang"] not in vt:
            continue
        (x1, _), (x2, _) = vt[q["tu_bang"]], vt[q["den_bang"]]
        y1, y2 = y_cot(q["tu_bang"], q["tu_cot"]), y_cot(q["den_bang"], q["den_cot"])
        if x2 > x1:
            a, b_ = x1 + W, x2
            d = f"M{a},{y1} C{a + 40},{y1} {b_ - 40},{y2} {b_},{y2}"
        elif x2 < x1:
            a, b_ = x1, x2 + W
            d = f"M{a},{y1} C{a - 40},{y1} {b_ + 40},{y2} {b_},{y2}"
        else:
            a = x1 + W
            d = f"M{a},{y1} C{a + 50},{y1} {a + 50},{y2} {a},{y2}"
        mau = "#1b7f3b" if q["trang_thai"] == "pass" else "#b3261e"
        duong.append(f'<path d="{d}" fill="none" stroke="{mau}" stroke-width="1.4" '
                     f'marker-end="url(#mui)"/>')

    rong = max(x for x, _ in vt.values()) + W + 80
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{rong}" height="{cao_max + 70}" '
           f'font-family="Segoe UI, Arial" font-size="12">',
           '<defs><marker id="mui" markerWidth="8" markerHeight="8" refX="7" refY="4" '
           'orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#5f6368"/></marker></defs>',
           '<rect width="100%" height="100%" fill="#fafafa"/>',
           *duong, *hop,
           f'<text x="30" y="{cao_max + 40}" fill="#5f6368">Sơ đồ thực thể – khóa nối '
           f'(FR-01). PK = khóa chính, FK = khóa ngoại; mũi tên xanh = test relationships '
           f'PASS. Sinh tự động từ manifest dbt.</text>',
           '</svg>']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(svg), encoding="utf-8")


def so_do_mermaid(bang: dict[str, dict], quan_he: list[dict]) -> str:
    out = ["erDiagram"]
    for ten, b in bang.items():
        out.append(f"    {ten} {{")
        for c in b["cot"]:
            kieu = re.sub(r"[^A-Za-z0-9_]", "_", c["kieu"] or "x")
            nhan = " PK" if c["cot"] in b["khoa_chinh"] else ""
            out.append(f"        {kieu} {c['cot']}{nhan}")
        out.append("    }")
    for q in quan_he:
        out.append(f'    {q["den_bang"]} ||--o{{ {q["tu_bang"]} : "{q["tu_cot"]}"')
    return "\n".join(out)


def module_hemis(nguon: str) -> str:
    if not nguon:
        return ""
    if nguon.startswith("cột tính"):
        return "Cột tính"
    bangs = []
    for b in re.findall(r"([a-z_]+)\.[a-z_]+", nguon):
        mod = MODULE.get(b, b)
        if mod not in bangs:
            bangs.append(mod)
    return "; ".join(bangs) or nguon


# ----------------------------------------------------------------- dashboard (FR-08, FR-09)
# Dashboard và kiểm tra FR-08 dùng CHUNG các hàm này -> số kiểm tra là số dashboard hiện.

def dash_nam_hoc() -> list[str]:
    _, d = truy_van("select nam_hoc from core.dim_nam_hoc order by nam_hoc")
    return [r[0] for r in d]


def dash_nganh() -> list[tuple[str, str, str]]:
    _, d = truy_van("select ma_nganh, ten_nganh, ma_don_vi from core.dim_nganh order by ma_nganh")
    return d


SQL_DASHBOARD = """
with chon as (
    select c.*,
           row_number() over (partition by c.ma_chi_so
                              order by case c.chieu when 'ngành' then 1 when 'đơn vị' then 2
                                       else 3 end) as uu_tien
    from core.fct_chi_so c
    where (c.nam_hoc = $nam_hoc or c.nam_hoc like 'khóa %')
      and (   (cast($nganh as varchar) is null and c.chieu = 'toàn trường')
           or (c.chieu = 'ngành'  and c.ma_chieu = cast($nganh as varchar))
           or (c.chieu = 'đơn vị' and c.ma_chieu = (select ma_don_vi from core.dim_nganh
                                                   where ma_nganh = cast($nganh as varchar))))
)
select d.ma_chi_so, d.ten_chi_so, d.don_vi_tinh, d.cong_thuc, d.cot_nguon,
       ch.nam_hoc, ch.chieu, ch.ma_chieu, ch.ten_chieu, ch.gia_tri
from core.dim_chi_so d
left join chon ch on ch.ma_chi_so = d.ma_chi_so and ch.uu_tien = 1
where d.nghiem_thu
order by d.ma_chi_so
"""


def dash_gia_tri(nam_hoc: str, ma_nganh: str | None = None) -> list[dict]:
    """Giá trị các chỉ số nghiệm thu cho (năm học, ngành) — ngành None = toàn trường.
    Chỉ số theo đơn vị (giảng viên) lấy giá trị của đơn vị quản lý ngành."""
    return truy_van_dict(SQL_DASHBOARD, {"nam_hoc": nam_hoc, "nganh": ma_nganh})


def dash_chuoi(ma_chi_so: str, chieu: str, ma_chieu: str) -> list[tuple[str, float]]:
    _, d = truy_van("select nam_hoc, gia_tri from core.fct_chi_so where ma_chi_so = ? "
                    "and chieu = ? and ma_chieu = ? order by nam_hoc",
                    [ma_chi_so, chieu, ma_chieu])
    return d


def dash_khong_nghiem_thu() -> list[dict]:
    return truy_van_dict("select ma_chi_so, ten_chi_so, ly_do_khong_nghiem_thu "
                         "from core.dim_chi_so where not nghiem_thu order by ma_chi_so")


# ----------------------------------------------------------------- 9 yêu cầu

def fr01_mo_hinh(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-01: kho có 5 thực thể với khóa nối được ghi trong sơ đồ."""
    kq = KetQua("FR-01", "Mô hình 5 thực thể + sơ đồ khóa nối", thu_muc=out)
    bang, quan_he = mo_hinh()
    ve_so_do_svg(bang, quan_he, out / "so_do_mo_hinh.svg")
    (out / "so_do_mo_hinh.md").write_text(
        "# Sơ đồ mô hình (Mermaid)\n\n```mermaid\n" + so_do_mermaid(bang, quan_he) + "\n```\n",
        encoding="utf-8")

    pk_tests = {t["test"]: t["trang_thai"] for t in lan.tests
                if t["test"].startswith(("unique_", "not_null_"))}
    thuc_the = []
    for tt, ten in THUC_THE_BAT_BUOC.items():
        b = bang.get(ten)
        n = lan.trang_thai.get(f"core.{ten}", (None, ""))[0]
        pk = b["khoa_chinh"] if b else []
        pk_ok = bool(pk) and all(pk_tests.get(f"unique_{ten}_{c}") == "pass" for c in pk)
        thuc_the.append({"thuc_the": tt, "bang": f"core.{ten}", "khoa_chinh": ", ".join(pk),
                         "so_dong": n if n is not None else "KHÔNG CÓ",
                         "kiem_tra_khoa": "ĐẠT" if pk_ok and n else "LỖI"})
    noi_fct = {q["den_bang"] for q in quan_he if q["tu_bang"] == "fct_nguoi_hoc_nam"}
    thieu_noi = [t for t in THUC_THE_BAT_BUOC.values() if t not in noi_fct]
    qh_ok = bool(quan_he) and all(q["trang_thai"] == "pass" for q in quan_he)

    kq.so_dong = thuc_the
    kq.chi_tiet = quan_he
    ghi_csv_dict(out / "thuc_the.csv", thuc_the)
    ghi_csv_dict(out / "khoa_noi.csv", quan_he)
    kq.dat = (all(t["kiem_tra_khoa"] == "ĐẠT" for t in thuc_the) and qh_ok and not thieu_noi)
    kq.tom_tat = [
        f"{sum(t['kiem_tra_khoa'] == 'ĐẠT' for t in thuc_the)}/5 thực thể có bảng và khóa chính đạt",
        f"{sum(q['trang_thai'] == 'pass' for q in quan_he)}/{len(quan_he)} khóa nối kiểm tra PASS",
        "fct_nguoi_hoc_nam nối đủ 5 thực thể" if not thieu_noi
        else f"fct_nguoi_hoc_nam chưa nối: {', '.join(thieu_noi)}",
        "Sơ đồ: so_do_mo_hinh.svg",
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-01 — Mô hình và sơ đồ khóa nối", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Thực thể bắt buộc", bang_md(["Thực thể", "Bảng", "Khóa chính", "Số dòng", "Khóa"],
                                     thuc_the)),
        ("Khóa nối (test relationships)", bang_md(["Từ bảng", "Cột", "Đến bảng", "Cột",
                                                   "Kiểm tra"], quan_he)),
        ("Sơ đồ", ["Mở `so_do_mo_hinh.svg` bằng trình duyệt. Bản Mermaid: `so_do_mo_hinh.md`."]),
    ])
    return kq


def fr02_nguon(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-02: mỗi cột kho phân tích ghi được bảng nguồn hoặc là cột tính."""
    kq = KetQua("FR-02", "Mỗi cột ghi bảng nguồn hoặc cột tính", thu_muc=out)
    bang, quan_he = mo_hinh()
    fk = {(q["tu_bang"], q["tu_cot"]): q["den_bang"] for q in quan_he}
    dong = []
    for ten, b in sorted(bang.items(), key=lambda x: (x[1]["schema"], x[0])):
        for c in b["cot"]:
            khoa = "PK" if c["cot"] in b["khoa_chinh"] else ""
            if (ten, c["cot"]) in fk:
                khoa = (khoa + " " if khoa else "") + "FK→" + fk[(ten, c["cot"])]
            dong.append({"bang": f"{b['schema']}.{ten}", "cot": c["cot"], "khoa": khoa,
                         "nguon": c["nguon"] or "THIẾU NGUỒN",
                         "loai": ("cột tính" if c["nguon"].startswith("cột tính")
                                  else "bản trích" if c["nguon"] else "THIẾU"),
                         "module_hemis": module_hemis(c["nguon"])})
    thieu = [d for d in dong if d["loai"] == "THIẾU"]
    t = tests_loc(lan.tests, ("test_cot_co_nguon",))
    kq.chi_tiet = dong
    ghi_csv_dict(out / "anh_xa_cot_nguon.csv", dong)
    kq.dat = bool(dong) and not thieu and tests_dat(t)
    kq.tom_tat = [
        f"{len(dong) - len(thieu)}/{len(dong)} cột có nguồn "
        f"({sum(d['loai'] == 'bản trích' for d in dong)} bản trích, "
        f"{sum(d['loai'] == 'cột tính' for d in dong)} cột tính)",
        f"test_cot_co_nguon: {t[0]['trang_thai'] if t else 'chưa chạy'}",
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-02 — Ánh xạ cột nguồn", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Ánh xạ từng cột", bang_md(["Bảng", "Cột", "Khóa", "Nguồn", "Loại", "Module HEMIS"],
                                    dong)),
    ])
    return kq


def fr03_an_danh(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-03: bản trích không có họ tên, số định danh, email hoặc số điện thoại."""
    kq = KetQua("FR-03", "Bản trích ẩn danh", thu_muc=out)
    _, dong_input = kiem_tra_input(SEEDS_LAM_VIEC)
    ten_cot = [{"bang": d["tep"], "cot": "(tên cột)", "kiem_tra": "không có cột nhạy cảm",
                "so_vi_pham": 0 if "nhạy cảm" not in str(d["trang_thai"]) else 1}
               for d in dong_input]
    _, cots = truy_van("select table_name, column_name from information_schema.columns "
                       "where table_schema = 'raw' order by table_name, ordinal_position")
    gia_tri = []
    con = ket_noi()
    try:
        for t, c in cots:
            r = con.execute(
                f"select count(*) filter (where v like '%@%.%'), "
                f"count(*) filter (where regexp_full_match(v, '0[0-9]{{9}}')), "
                f"count(*) filter (where regexp_full_match(v, '[0-9]{{9}}|[0-9]{{12}}')) "
                f"from (select cast(\"{c}\" as varchar) as v from raw.\"{t}\")").fetchone()
            gia_tri.append({"bang": f"raw.{t}", "cot": c,
                            "kiem_tra": "giá trị email / SĐT / CMND-CCCD",
                            "so_vi_pham": sum(r)})
        ma = []
        for t, c in (("nguoi_hoc_nam", "ma_nguoi_hoc_bam"), ("can_bo_nam", "ma_can_bo_bam")):
            n = con.execute(f"select count(*) from raw.{t} where length({c}) <> 16 or "
                            f"translate(lower({c}), '0123456789abcdef', '') <> ''").fetchone()[0]
            ma.append({"bang": f"raw.{t}", "cot": c, "kiem_tra": "mã băm 16 ký tự hex",
                       "so_vi_pham": n})
    finally:
        con.close()
    dong = ten_cot + ma + gia_tri
    t = tests_loc(lan.tests, ("test_an_danh",))
    kq.chi_tiet = dong
    ghi_csv_dict(out / "kiem_tra_an_danh.csv", dong)
    vi_pham = sum(d["so_vi_pham"] for d in dong)
    kq.dat = vi_pham == 0 and tests_dat(t)
    kq.tom_tat = [
        f"Tên cột: {len(ten_cot)} tệp, không có cột họ tên / email / SĐT / số định danh"
        if all(d["so_vi_pham"] == 0 for d in ten_cot) else "Có tệp chứa cột nhạy cảm",
        f"Mã người học, cán bộ là mã băm hex16: "
        f"{'đúng' if all(d['so_vi_pham'] == 0 for d in ma) else 'SAI'}",
        f"Quét giá trị {len(gia_tri)} cột raw: {sum(d['so_vi_pham'] for d in gia_tri)} giá trị nhạy cảm",
        f"test_an_danh: {t[0]['trang_thai'] if t else 'chưa chạy'}",
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-03 — Ẩn danh bản trích", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Chi tiết kiểm tra", bang_md(["Bảng", "Cột", "Kiểm tra", "Vi phạm"], dong)),
    ])
    return kq


def fr04_chay_dbt(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-04: một lệnh tạo đủ bảng từ bản trích."""
    kq = KetQua("FR-04", "Một lệnh dbt build tạo đủ bảng", thu_muc=out)
    out.mkdir(parents=True, exist_ok=True)
    if lan.log.exists():
        shutil.copyfile(lan.log, out / "dbt_build.log")
    ghi_csv(out / "ket_qua_test.csv", ["test", "trang_thai", "so_dong_vi_pham"], lan.tests)
    kq.so_dong = [{"bang": t, "so_dong": n} for t, (n, _) in lan.trang_thai.items()]
    ghi_csv(out / "so_dong_tung_bang.csv", ["bang", "so_dong"], kq.so_dong)
    for b in BANG_CORE:
        if f"core.{b}" in lan.trang_thai:
            xuat_bang(f"core.{b}", out / "core" / f"{b}.csv")
    if "audit.loi_khoa" in lan.trang_thai:
        xuat_bang("audit.loi_khoa", out / "audit" / "loi_khoa.csv")

    thieu = [b for b in BANG_CORE if f"core.{b}" not in lan.trang_thai]
    so_pass = sum(t["trang_thai"] == "pass" for t in lan.tests)
    kq.dat = lan.rc == 0 and not thieu and tests_dat(lan.tests)
    kq.tom_tat = [
        f"dbt build mã thoát {lan.rc}",
        f"{len(lan.trang_thai)} bảng được tạo; đủ {len(BANG_CORE) - len(thieu)}/{len(BANG_CORE)} "
        f"bảng core",
        f"Kiểm tra: {so_pass}/{len(lan.tests)} PASS",
    ] + ([f"Thiếu bảng: {', '.join(thieu)}"] if thieu else [])
    ghi_bao_cao(out / "BAO_CAO.md", "FR-04 — Một lệnh tạo đủ bảng", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Số dòng từng bảng", bang_md(["Bảng", "Số dòng"], kq.so_dong)),
        ("Kết quả kiểm tra", bang_md(["Test", "Trạng thái", "Vi phạm"], bo_uid(lan.tests))),
    ])
    return kq


def fr05_chay_lai(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-05: chạy lần thứ hai trên cùng bản trích, số dòng (và nội dung) không đổi."""
    kq = KetQua("FR-05", "Chạy lại hai lần ra cùng kết quả", thu_muc=out)
    out.mkdir(parents=True, exist_ok=True)
    if lan.log.exists():
        shutil.copyfile(lan.log, out / "dbt_build_lan1.log")
    log("===== LẦN CHẠY 2 (FR-05) =====")
    rc = chay_dbt_build(log, out / "dbt_build_lan2.log")
    if lan.rc != 0 or rc != 0:
        kq.tom_tat = [f"dbt build lỗi (lần 1 mã {lan.rc}, lần 2 mã {rc})"]
        return kq
    a, b = lan.trang_thai, chup_trang_thai()
    for t in sorted(set(a) | set(b)):
        n1, h1 = a.get(t, (None, None))
        n2, h2 = b.get(t, (None, None))
        kq.so_sanh.append({
            "bang": t, "so_dong_lan_1": n1, "so_dong_lan_2": n2,
            "so_dong": "giống" if n1 == n2 else "KHÁC",
            "noi_dung_md5": "giống" if h1 == h2 else "KHÁC",
            "ket_qua": "ĐẠT" if (n1 == n2 and h1 == h2) else "LỖI"})
    ghi_csv_dict(out / "so_sanh_hai_lan.csv", kq.so_sanh)
    so_dat = sum(r["ket_qua"] == "ĐẠT" for r in kq.so_sanh)
    kq.dat = bool(kq.so_sanh) and so_dat == len(kq.so_sanh)
    kq.tom_tat = [f"{so_dat}/{len(kq.so_sanh)} bảng giống nhau cả số dòng và nội dung (md5)"]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-05 — Chạy lại hai lần", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("So sánh từng bảng", bang_md(
            ["Bảng", "Số dòng lần 1", "Số dòng lần 2", "Số dòng", "Nội dung", "Kết quả"],
            kq.so_sanh)),
    ])
    return kq


def fr06_bang_loi(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-06: dòng thiếu khóa vào bảng lỗi, không vào bảng fact / bảng chỉ số."""
    kq = KetQua("FR-06", "Dòng thiếu khóa vào bảng lỗi", thu_muc=out)
    kq.bang_loi = doc_bang_loi()
    ghi_csv(out / "loi_khoa.csv", ["bang_nguon", "khoa_nguon", "ma_nganh", "ma_ctdt",
                                   "nam_hoc", "ly_do"], kq.bang_loi)
    doi_soat = doi_soat_so_dong()
    ghi_csv_dict(out / "doi_soat_so_dong.csv", doi_soat)
    _, lot = truy_van("""
        select count(*) from audit.loi_khoa l join core.fct_nguoi_hoc_nam f
          on l.bang_nguon='nguoi_hoc_nam' and f.ma_nguoi_hoc_bam=l.ma_doi_tuong_bam
         and f.nam_hoc=l.nam_hoc""")
    so_lot = lot[0][0]
    _, lot_cs = truy_van("""
        select count(*) from core.fct_chi_so c
        where (c.nam_hoc not like 'khóa %' and c.nam_hoc not in (select nam_hoc from core.dim_nam_hoc))
           or (c.chieu = 'ngành' and c.ma_chieu not in (select ma_nganh from core.dim_nganh))""")
    so_lot_cs = lot_cs[0][0]
    tests = tests_loc(lan.tests, TEST_FR06)
    ghi_csv(out / "ket_qua_test_fr06.csv", ["test", "trang_thai", "so_dong_vi_pham"], tests)
    doi_soat_ok = all(d["khop"] == "ĐẠT" for d in doi_soat)
    kq.dat = bool(lan.rc == 0 and tests_dat(tests) and doi_soat_ok and so_lot == 0
                  and so_lot_cs == 0)
    kq.so_dong = doi_soat
    kq.tom_tat = [
        f"Bảng lỗi audit.loi_khoa: {len(kq.bang_loi)} dòng",
        *[f"{d['bang_nguon']}: {d['so_dong_nguon']} nguồn = {d['so_dong_fct']} fact + "
          f"{d['so_dong_loi']} lỗi ({d['khop']})" for d in doi_soat],
        f"Dòng lỗi lọt vào fact: {so_lot}; lọt vào bảng chỉ số: {so_lot_cs}",
        f"Kiểm tra FR-06: {sum(t['trang_thai'] == 'pass' for t in tests)}/{len(tests)} PASS",
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-06 — Bảng lỗi khóa", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Dòng lỗi", bang_md(["Bảng nguồn", "Khóa", "Ngành", "CTĐT", "Năm học", "Lý do"],
                             kq.bang_loi)),
        ("Đối soát số dòng", bang_md(["Bảng nguồn", "Nguồn", "Fact", "Lỗi", "Khớp"], doi_soat)),
        ("Kiểm tra", bang_md(["Test", "Trạng thái", "Vi phạm"], bo_uid(tests))),
    ])
    return kq


def fr07_chi_so(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-07: 8–12 chỉ số, mỗi chỉ số có mã, tên, công thức, cột nguồn, đơn vị tính."""
    kq = KetQua("FR-07", "8–12 chỉ số có công thức và cột nguồn", thu_muc=out)
    ds = truy_van_dict("""
        select d.ma_chi_so, d.ten_chi_so, d.cong_thuc, d.cot_nguon, d.don_vi_tinh,
               case when d.nghiem_thu then 'có' else 'không' end as nghiem_thu,
               coalesce(d.ly_do_khong_nghiem_thu, '') as ghi_chu,
               (select count(*) from core.fct_chi_so c where c.ma_chi_so = d.ma_chi_so) as so_dong
        from core.dim_chi_so d order by d.ma_chi_so""")
    ghi_csv_dict(out / "danh_muc_chi_so.csv", ds)
    xuat_bang("core.fct_chi_so", out / "fct_chi_so.csv")
    tests = tests_loc(lan.tests, TEST_FR07)
    ghi_csv(out / "ket_qua_test_fr07.csv", ["test", "trang_thai", "so_dong_vi_pham"], tests)
    nt = [d for d in ds if d["nghiem_thu"] == "có"]
    du_thuoc_tinh = all(d["ten_chi_so"] and d["cong_thuc"] and d["cot_nguon"]
                        and d["don_vi_tinh"] for d in nt)
    co_so = all(d["so_dong"] > 0 for d in nt)
    kq.chi_tiet = ds
    kq.dat = 8 <= len(nt) <= 12 and du_thuoc_tinh and co_so and tests_dat(tests)
    loai = [d["ma_chi_so"] for d in ds if d["nghiem_thu"] != "có"]
    kq.tom_tat = [
        f"{len(nt)} chỉ số nghiệm thu (yêu cầu 8–12)",
        "Đủ mã, tên, công thức, cột nguồn, đơn vị tính" if du_thuoc_tinh else "Thiếu thuộc tính",
        f"core.fct_chi_so: {sum(d['so_dong'] for d in ds)} dòng giá trị",
    ] + ([f"Không nghiệm thu: {', '.join(loai)} (không có cột nguồn)"] if loai else [])
    ghi_bao_cao(out / "BAO_CAO.md", "FR-07 — Danh mục chỉ số", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Danh mục chỉ số", bang_md(["Mã", "Tên", "Công thức", "Cột nguồn", "Đơn vị",
                                     "Nghiệm thu", "Ghi chú", "Số dòng"], ds)),
        ("Kiểm tra", bang_md(["Test", "Trạng thái", "Vi phạm"], bo_uid(tests))),
    ])
    return kq


def kiem_tra_dashboard_khong_sua() -> list[str]:
    """Rà soát mã dashboard: không có ô nhập; combobox chỉ chọn (readonly)."""
    src = (APP / "dashboard.py").read_text(encoding="utf-8")
    loi = [w for w in ("Entry(", "Spinbox(", "ScrolledText(", "tk.Text(", "ttk.Text(")
           if w in src]
    for m in re.finditer(r"Combobox\((.*?)\)", src, re.S):
        if "readonly" not in m.group(1):
            loi.append("Combobox không readonly")
    return loi


def fr08_dashboard(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-08: giá trị trên dashboard bằng giá trị truy vấn từ bảng chỉ số; không sửa được."""
    kq = KetQua("FR-08", "Dashboard = giá trị bảng chỉ số, không sửa số", thu_muc=out)
    nam = dash_nam_hoc()
    nganh = [None] + [n[0] for n in dash_nganh()]
    dong = []
    for nh in nam:
        for ng in nganh:
            for d in dash_gia_tri(nh, ng):
                if d["gia_tri"] is None:
                    continue
                _, r = truy_van("select gia_tri from core.fct_chi_so where ma_chi_so = ? "
                                "and nam_hoc = ? and chieu = ? and ma_chieu = ?",
                                [d["ma_chi_so"], d["nam_hoc"], d["chieu"], d["ma_chieu"]])
                sql_v = r[0][0] if r else None
                dong.append({"bo_loc_nam_hoc": nh, "bo_loc_nganh": ng or "Toàn trường",
                             "ma_chi_so": d["ma_chi_so"], "ky": d["nam_hoc"],
                             "pham_vi": d["ten_chieu"], "dashboard": d["gia_tri"],
                             "truy_van_bang_chi_so": sql_v,
                             "khop": "ĐẠT" if sql_v == d["gia_tri"] else "LỖI"})
    # Đối chiếu độc lập với đáp án của giảng viên (chiều toàn trường)
    dap_an = []
    for d in truy_van_dict("select * from raw.dap_an_chi_so where chieu = 'toàn trường' "
                           "order by ma_chi_so, nam_hoc_hoac_khoa"):
        ma = d["ma_chi_so"].replace("-tong", "")
        ky = d["nam_hoc_hoac_khoa"]
        nh = ky if ky in nam else nam[-1]
        hien = next((x["gia_tri"] for x in dash_gia_tri(nh, None)
                     if x["ma_chi_so"] == ma and x["nam_hoc"] == ky), None)
        dap_an.append({"ma_chi_so": d["ma_chi_so"], "ky": ky, "dap_an": d["gia_tri"],
                       "dashboard": hien,
                       "khop": "ĐẠT" if hien is not None and abs(hien - d["gia_tri"]) <= 0.005
                       else "LỖI"})
    # Chỉ đọc: kết nối dashboard không ghi được
    con = ket_noi()
    try:
        con.execute("create table core.thu_ghi as select 1")
        chi_doc = False
        con.execute("drop table core.thu_ghi")
    except duckdb.Error:
        chi_doc = True
    finally:
        con.close()
    loi_ui = kiem_tra_dashboard_khong_sua()

    ghi_csv_dict(out / "doi_chieu_dashboard_bang_chi_so.csv", dong)
    ghi_csv_dict(out / "doi_chieu_dashboard_dap_an.csv", dap_an)
    kq.chi_tiet = dap_an + []
    kq.so_sanh = dong
    ok1 = bool(dong) and all(d["khop"] == "ĐẠT" for d in dong)
    ok2 = bool(dap_an) and all(d["khop"] == "ĐẠT" for d in dap_an)
    kq.dat = ok1 and ok2 and chi_doc and not loi_ui
    kq.tom_tat = [
        f"Dashboard = bảng chỉ số: {sum(d['khop'] == 'ĐẠT' for d in dong)}/{len(dong)} ô khớp "
        f"({len(nam)} năm học × {len(nganh)} lựa chọn ngành)",
        f"Dashboard = đáp án giảng viên: {sum(d['khop'] == 'ĐẠT' for d in dap_an)}/{len(dap_an)}",
        f"Kết nối dashboard chỉ đọc: {'đúng' if chi_doc else 'SAI'}",
        "Không có ô nhập/sửa số trên dashboard" if not loi_ui else "Có ô nhập: " + ", ".join(loi_ui),
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-08 — Dashboard đọc đúng bảng chỉ số", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Đối chiếu với đáp án", bang_md(["Mã", "Kỳ", "Đáp án", "Dashboard", "Khớp"], dap_an)),
        ("Đối chiếu dashboard với bảng chỉ số",
         ["Xem `doi_chieu_dashboard_bang_chi_so.csv` (mỗi dòng một ô trên dashboard)."]),
    ])
    return kq


def fr09_mot_kho(out: Path, lan: LanDung, log: Log) -> KetQua:
    """FR-09: dashboard đọc cùng cơ sở do pipeline tạo."""
    kq = KetQua("FR-09", "Dashboard đọc cùng kho pipeline tạo", thu_muc=out)
    sys.path.insert(0, str(APP))
    import dashboard  # noqa: E402  (không tạo cửa sổ, chỉ đọc cấu hình)

    p_pipe, p_dash = DB.resolve(), Path(dashboard.NGUON).resolve()
    cung_file = p_pipe == p_dash and p_pipe.exists()
    md5_pipe = lan.trang_thai.get("core.fct_chi_so", (0, ""))
    md5_dash = chup_trang_thai().get("core.fct_chi_so", (0, ""))
    cung_bang = bool(md5_pipe[1]) and md5_pipe == md5_dash
    cac_file = sorted(str(p.name) for p in DB.parent.glob("*.duckdb"))
    dong = [
        {"muc": "File kho pipeline ghi (KHO_DUCKDB_PATH)", "gia_tri": str(p_pipe)},
        {"muc": "File kho dashboard đọc (dashboard.NGUON)", "gia_tri": str(p_dash)},
        {"muc": "Cùng một file", "gia_tri": "ĐẠT" if cung_file else "LỖI"},
        {"muc": "core.fct_chi_so sau dbt build (số dòng, md5)", "gia_tri": f"{md5_pipe[0]}, {md5_pipe[1]}"},
        {"muc": "core.fct_chi_so dashboard đọc (số dòng, md5)", "gia_tri": f"{md5_dash[0]}, {md5_dash[1]}"},
        {"muc": "Cùng nội dung bảng chỉ số", "gia_tri": "ĐẠT" if cung_bang else "LỖI"},
        {"muc": "Các file kho trong output/kho_du_lieu", "gia_tri": ", ".join(cac_file)},
    ]
    ghi_csv_dict(out / "mot_kho.csv", dong)
    kq.chi_tiet = dong
    kq.dat = cung_file and cung_bang and len(cac_file) == 1
    kq.tom_tat = [
        f"Pipeline và dashboard cùng dùng {p_pipe.name}" if cung_file else "Khác file kho",
        f"core.fct_chi_so: {md5_dash[0]} dòng, md5 giống bản pipeline vừa dựng"
        if cung_bang else "Nội dung bảng chỉ số khác bản pipeline dựng",
        f"Số file kho: {len(cac_file)} (một kho chung, không dựng hai kho)",
    ]
    ghi_bao_cao(out / "BAO_CAO.md", "FR-09 — Một kho chung", kq.dat, [
        ("Tóm tắt", ["- " + x for x in kq.tom_tat]),
        ("Chi tiết", bang_md(["Mục", "Giá trị"], dong)),
    ])
    return kq


# Tên dễ hiểu: nói rõ yêu cầu kiểm tra điều gì (hiện trên app và trong TONG_HOP.md).
TEN_YEU_CAU = {
    "FR-01": "Kho có đủ 5 bảng chính và các bảng nối được với nhau",
    "FR-02": "Mỗi cột trong kho ghi rõ lấy từ đâu",
    "FR-03": "Dữ liệu không chứa thông tin cá nhân",
    "FR-04": "Một lệnh tạo đủ các bảng của kho",
    "FR-05": "Chạy lại lần 2 ra kết quả giống hệt",
    "FR-06": "Dòng thiếu mã được tách ra bảng lỗi",
    "FR-07": "Có 9 chỉ số, mỗi chỉ số có công thức",
    "FR-08": "Dashboard hiện đúng số, không sửa tay được",
    "FR-09": "Dashboard đọc đúng kho do pipeline tạo",
}

YEU_CAU = {
    "FR-01": ("FR01_mo_hinh", fr01_mo_hinh),
    "FR-02": ("FR02_nguon_cot", fr02_nguon),
    "FR-03": ("FR03_an_danh", fr03_an_danh),
    "FR-04": ("FR04_mot_lenh_tao_bang", fr04_chay_dbt),
    "FR-05": ("FR05_chay_lai_hai_lan", fr05_chay_lai),
    "FR-06": ("FR06_bang_loi_khoa", fr06_bang_loi),
    "FR-07": ("FR07_chi_so", fr07_chi_so),
    "FR-08": ("FR08_dashboard", fr08_dashboard),
    "FR-09": ("FR09_mot_kho", fr09_mot_kho),
}


def chay(input_dir: Path, output_dir: Path, chon: list[str], log: Log) -> tuple[Path, list[KetQua]]:
    """Dựng kho MỘT lần bằng `dbt build`, rồi lập báo cáo cho các yêu cầu đã chọn.
    FR-05 chạy thêm lần thứ hai (để cuối cùng) và so với lần đầu."""
    ok, _ = kiem_tra_input(input_dir)
    if not ok:
        raise ValueError("Thư mục input không hợp lệ (thiếu tệp/cột hoặc có cột nhạy cảm).")
    log(f"Input: {input_dir}")
    chuan_bi_input(input_dir, log)

    phien = output_dir / dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    phien.mkdir(parents=True, exist_ok=True)
    log("\n########## DỰNG KHO (dbt build) ##########")
    lan = dung_kho(phien / "dbt_build.log", log)

    thu_tu = sorted(chon, key=lambda m: (m == "FR-05", m))
    ket_qua = []
    for ma in thu_tu:
        ten_tm, ham = YEU_CAU[ma]
        log(f"\n########## {ma} ##########")
        out = phien / ten_tm
        out.mkdir(parents=True, exist_ok=True)
        try:
            kq = ham(out, lan, log)
        except Exception as e:  # noqa: BLE001 — báo KHÔNG ĐẠT thay vì dừng cả lần chạy
            kq = KetQua(ma, YEU_CAU[ma][0], thu_muc=out, tom_tat=[f"Lỗi: {e}"])
        kq.ten = TEN_YEU_CAU[ma]
        log(f"=> {ma}: {'ĐẠT' if kq.dat else 'KHÔNG ĐẠT'}  ·  " + " · ".join(kq.tom_tat))
        ket_qua.append(kq)
    ket_qua.sort(key=lambda k: k.ma)

    with (phien / "TONG_HOP.md").open("w", encoding="utf-8") as f:
        f.write("# Tổng hợp lần chạy — SRS-TTTN-E3, Nhóm 18\n\n")
        f.write(f"- Input: `{input_dir}`\n- Kho: `{DB}`\n- Thời điểm: {phien.name}\n\n")
        f.write("| Yêu cầu | Nội dung | Kết quả | Tóm tắt | Thư mục |\n|---|---|---|---|---|\n")
        for k in ket_qua:
            f.write(f"| {k.ma} | {k.ten} | {'ĐẠT' if k.dat else 'KHÔNG ĐẠT'} | "
                    f"{'; '.join(k.tom_tat)} | `{k.thu_muc.name if k.thu_muc else ''}` |\n")
    return phien, ket_qua
