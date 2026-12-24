from __future__ import annotations

import os
import queue
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kho_core as core  # noqa: E402

INPUT_MAC_DINH = core.SEEDS                          # kho_kiem_dinh/input
OUTPUT_MAC_DINH = core.GOC / "output" / "lan_chay"   # kho_kiem_dinh/output/lan_chay

MO_TA = core.TEN_YEU_CAU   # tên dễ hiểu của FR-01..FR-09 (dùng chung với báo cáo)
NHOM = [
    ("Thiết kế kho  ·  Phan Thị Quỳnh Anh", ["FR-01", "FR-02", "FR-03"]),
    ("Pipeline dbt  ·  Nguyễn Đức Hùng", ["FR-04", "FR-05", "FR-06"]),
    ("Chỉ số & dashboard  ·  Lê Thanh Hiếu", ["FR-07", "FR-08", "FR-09"]),
]

XANH, DO, XAM = "#1b7f3b", "#b3261e", "#5f6368"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Kho dữ liệu kiểm định — Nhóm 18 (SRS-TTTN-E3)")
        self.geometry("1240x840")
        self.minsize(1000, 700)
        self.q: queue.Queue = queue.Queue()
        self.dang_chay = False
        self.phien_cuoi: Path | None = None

        self._style()
        self._dung_giao_dien()
        self.kiem_tra_input()
        self.after(100, self._doc_queue)

    # ------------------------------------------------------------ giao diện
    def _style(self) -> None:
        s = ttk.Style(self)
        if "vista" in s.theme_names():
            s.theme_use("vista")
        s.configure("TieuDe.TLabel", font=("Segoe UI", 15, "bold"))
        s.configure("Phu.TLabel", font=("Segoe UI", 9), foreground=XAM)
        s.configure("Muc.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        s.configure("Chay.TButton", font=("Segoe UI", 11, "bold"), padding=(18, 8))
        s.configure("Treeview", rowheight=24, font=("Segoe UI", 9))
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _dung_giao_dien(self) -> None:
        goc = ttk.Frame(self, padding=12)
        goc.pack(fill="both", expand=True)

        ttk.Label(goc, text="Kho dữ liệu giáo dục phục vụ kiểm định chất lượng",
                  style="TieuDe.TLabel").pack(anchor="w")
        ttk.Label(goc, text="SRS-TTTN-E3 · Nhóm 18 · Phan Thị Quỳnh Anh, Nguyễn Đức Hùng, "
                            "Lê Thanh Hiếu · FR-01 … FR-09 · dbt + DuckDB",
                  style="Phu.TLabel").pack(anchor="w", pady=(0, 10))

        tren = ttk.Frame(goc)
        tren.pack(fill="x")
        tren.columnconfigure(0, weight=3)
        tren.columnconfigure(1, weight=2)

        # --- 1. Input
        f1 = ttk.Labelframe(tren, text="1. Dữ liệu đầu vào (bản trích CSV)",
                            style="Muc.TLabelframe", padding=8)
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.v_input = tk.StringVar(value=str(INPUT_MAC_DINH))
        hang = ttk.Frame(f1)
        hang.pack(fill="x")
        ttk.Entry(hang, textvariable=self.v_input).pack(side="left", fill="x", expand=True)
        ttk.Button(hang, text="Chọn thư mục…", command=self.chon_input).pack(side="left", padx=4)
        ttk.Button(hang, text="Kiểm tra", command=self.kiem_tra_input).pack(side="left")
        self.tv_input = self._bang(f1, [("tep", "Tệp", 170), ("vai_tro", "Vai trò", 120),
                                        ("trang_thai", "Trạng thái", 150),
                                        ("so_dong", "Số dòng", 60)], cao=8)
        self.lb_input = ttk.Label(f1, text="")
        self.lb_input.pack(anchor="w", pady=(4, 0))

        # --- 2. Chọn yêu cầu
        f2 = ttk.Labelframe(tren, text="2. Chọn yêu cầu cần chạy",
                            style="Muc.TLabelframe", padding=8)
        f2.grid(row=0, column=1, sticky="nsew")
        self.v_chon = {}
        for ten_nhom, ds in NHOM:
            ttk.Label(f2, text=ten_nhom, font=("Segoe UI", 9, "bold")).pack(anchor="w",
                                                                              pady=(2, 0))
            for ma in ds:
                v = tk.BooleanVar(value=True)
                self.v_chon[ma] = v
                ttk.Checkbutton(f2, text=f"{ma}   {MO_TA[ma]}", variable=v).pack(anchor="w",
                                                                                padx=(10, 0))
        h = ttk.Frame(f2)
        h.pack(anchor="w", pady=(6, 0))
        ttk.Button(h, text="Chọn tất cả", command=lambda: self._chon_het(True)).pack(side="left")
        ttk.Button(h, text="Bỏ chọn", command=lambda: self._chon_het(False)).pack(side="left",
                                                                                padx=4)

        # --- 3. Output
        f3 = ttk.Labelframe(goc, text="3. Thư mục kết quả (output)",
                            style="Muc.TLabelframe", padding=8)
        f3.pack(fill="x", pady=8)
        self.v_output = tk.StringVar(value=str(OUTPUT_MAC_DINH))
        hang = ttk.Frame(f3)
        hang.pack(fill="x")
        ttk.Entry(hang, textvariable=self.v_output).pack(side="left", fill="x", expand=True)
        ttk.Button(hang, text="Chọn thư mục…", command=self.chon_output).pack(side="left", padx=4)
        ttk.Button(hang, text="Mở thư mục output", command=self.mo_output).pack(side="left")

        # --- nút chạy
        hang = ttk.Frame(goc)
        hang.pack(fill="x", pady=(0, 8))
        self.bt_chay = ttk.Button(hang, text="▶  Chạy", style="Chay.TButton", command=self.chay)
        self.bt_chay.pack(side="left")
        self.pb = ttk.Progressbar(hang, mode="indeterminate", length=220)
        self.pb.pack(side="left", padx=12)
        self.lb_tt = ttk.Label(hang, text="Sẵn sàng.", font=("Segoe UI", 10))
        self.lb_tt.pack(side="left")
        self.bt_mo_phien = ttk.Button(hang, text="Mở kết quả lần chạy này",
                                      command=self.mo_phien, state="disabled")
        self.bt_mo_phien.pack(side="right")
        ttk.Button(hang, text="📊  Mở Dashboard", command=self.mo_dashboard).pack(side="right",
                                                                                padx=6)

        # --- kết quả
        nb = ttk.Notebook(goc)
        nb.pack(fill="both", expand=True)
        self.nb = nb

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="Kết quả")
        self.tv_kq = self._bang(t, [("ma", "Yêu cầu", 70), ("ten", "Nội dung", 260),
                                    ("kq", "Kết quả", 100), ("ct", "Chi tiết", 560)],
                                cao=6, mo_rong=True)
        self.tv_kq.tag_configure("dat", foreground=XANH)
        self.tv_kq.tag_configure("loi", foreground=DO)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-01 · Mô hình")
        h = ttk.Frame(t)
        h.pack(fill="x")
        self.lb_mh = ttk.Label(h, text="", font=("Segoe UI", 10, "bold"))
        self.lb_mh.pack(side="left")
        self.bt_so_do = ttk.Button(h, text="Mở sơ đồ (SVG)", command=self.mo_so_do,
                                   state="disabled")
        self.bt_so_do.pack(side="right")
        self.tv_tt = self._bang(t, [("thuc_the", "Thực thể", 120), ("bang", "Bảng", 200),
                                    ("khoa_chinh", "Khóa chính", 200), ("so_dong", "Số dòng", 80),
                                    ("kiem_tra_khoa", "Khóa", 70)], cao=5)
        self.tv_qh = self._bang(t, [("tu_bang", "Từ bảng", 170), ("tu_cot", "Cột", 150),
                                    ("den_bang", "→ Đến bảng", 170), ("den_cot", "Cột", 150),
                                    ("trang_thai", "Kiểm tra", 90)], mo_rong=True)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-02 · Nguồn cột")
        self.tv_ng = self._bang(t, [("bang", "Bảng", 190), ("cot", "Cột", 160),
                                    ("khoa", "Khóa", 150), ("nguon", "Nguồn", 330),
                                    ("loai", "Loại", 80), ("module_hemis", "Module HEMIS", 250)],
                                mo_rong=True)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-04 · Số dòng")
        self.tv_sd = self._bang(t, [("bang", "Bảng", 380), ("so_dong", "Số dòng", 100)],
                                mo_rong=True)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-05 · So sánh 2 lần")
        self.tv_ss = self._bang(t, [("bang", "Bảng", 300), ("n1", "Số dòng lần 1", 110),
                                    ("n2", "Số dòng lần 2", 110), ("sd", "Số dòng", 80),
                                    ("md5", "Nội dung (md5)", 120), ("kq", "Kết quả", 80)],
                                mo_rong=True)
        self.tv_ss.tag_configure("dat", foreground=XANH)
        self.tv_ss.tag_configure("loi", foreground=DO)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-06 · Bảng lỗi khóa")
        self.lb_doi_soat = ttk.Label(t, text="", font=("Segoe UI", 10, "bold"))
        self.lb_doi_soat.pack(anchor="w")
        self.tv_loi = self._bang(t, [("bang_nguon", "Bảng nguồn", 110),
                                     ("khoa_nguon", "Khóa nguồn", 330),
                                     ("ma_nganh", "Ngành", 75), ("ma_ctdt", "CTĐT", 130),
                                     ("nam_hoc", "Năm học", 85), ("ly_do", "Lý do", 420)],
                                 mo_rong=True)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-07 · Chỉ số")
        self.tv_cs = self._bang(t, [("ma_chi_so", "Mã", 50), ("ten_chi_so", "Tên", 260),
                                    ("cong_thuc", "Công thức", 380),
                                    ("cot_nguon", "Cột nguồn", 200),
                                    ("don_vi_tinh", "Đơn vị", 80),
                                    ("nghiem_thu", "Nghiệm thu", 80),
                                    ("so_dong", "Số dòng", 70)], mo_rong=True)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="FR-08 · Dashboard vs đáp án")
        self.lb_db = ttk.Label(t, text="", font=("Segoe UI", 10, "bold"))
        self.lb_db.pack(anchor="w")
        self.tv_db = self._bang(t, [("ma_chi_so", "Mã", 90), ("ky", "Năm học / khóa", 130),
                                    ("dap_an", "Đáp án giảng viên", 140),
                                    ("dashboard", "Dashboard hiện", 140),
                                    ("khop", "Khớp", 80)], mo_rong=True)
        self.tv_db.tag_configure("dat", foreground=XANH)
        self.tv_db.tag_configure("loi", foreground=DO)

        t = ttk.Frame(nb, padding=6)
        nb.add(t, text="Nhật ký dbt")
        self.txt = ScrolledText(t, font=("Consolas", 9), wrap="none", height=10)
        self.txt.pack(fill="both", expand=True)
        self.txt.tag_configure("dat", foreground=XANH)
        self.txt.tag_configure("loi", foreground=DO)
        self.txt.tag_configure("muc", font=("Consolas", 9, "bold"))

    def _bang(self, cha, cot, cao=10, mo_rong=False) -> ttk.Treeview:
        khung = ttk.Frame(cha)
        khung.pack(fill="both", expand=mo_rong, pady=(6, 0))
        tv = ttk.Treeview(khung, columns=[c[0] for c in cot], show="headings", height=cao)
        for ma, ten, rong in cot:
            tv.heading(ma, text=ten)
            tv.column(ma, width=rong, anchor="w", stretch=True)
        sb = ttk.Scrollbar(khung, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return tv

    @staticmethod
    def _xoa(tv: ttk.Treeview) -> None:
        tv.delete(*tv.get_children())

    # ------------------------------------------------------------ hành động
    def chon_input(self) -> None:
        d = filedialog.askdirectory(title="Chọn thư mục bản trích CSV",
                                    initialdir=self.v_input.get())
        if d:
            self.v_input.set(d)
            self.kiem_tra_input()

    def chon_output(self) -> None:
        d = filedialog.askdirectory(title="Chọn thư mục kết quả",
                                    initialdir=self.v_output.get())
        if d:
            self.v_output.set(d)

    def kiem_tra_input(self) -> bool:
        self._xoa(self.tv_input)
        p = Path(self.v_input.get())
        if not p.is_dir():
            self.lb_input.configure(text="✖ Thư mục không tồn tại.", foreground=DO)
            return False
        ok, dong = core.kiem_tra_input(p)
        for d in dong:
            self.tv_input.insert("", "end", values=(d["tep"], d["vai_tro"], d["trang_thai"],
                                                    d["so_dong"]))
        if ok:
            self.lb_input.configure(text=f"✔ Đủ {len(dong)} tệp, đúng cột, không có cột nhạy cảm.",
                                    foreground=XANH)
        else:
            self.lb_input.configure(text="✖ Input chưa hợp lệ — xem cột Trạng thái.",
                                    foreground=DO)
        return ok

    def _mo(self, p: Path) -> None:
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(str(p))  # type: ignore[attr-defined]

    def mo_output(self) -> None:
        self._mo(Path(self.v_output.get()))

    def mo_phien(self) -> None:
        if self.phien_cuoi:
            self._mo(self.phien_cuoi)

    def _chon_het(self, gt: bool) -> None:
        for v in self.v_chon.values():
            v.set(gt)

    def mo_dashboard(self) -> None:
        if self.dang_chay:
            messagebox.showinfo("Đang chạy", "Pipeline đang ghi kho. Mở dashboard sau khi chạy xong.")
            return
        import dashboard  # noqa: PLC0415
        dashboard.Dashboard(self)

    def mo_so_do(self) -> None:
        if self.phien_cuoi:
            p = self.phien_cuoi / "FR01_mo_hinh" / "so_do_mo_hinh.svg"
            if p.exists():
                os.startfile(str(p))  # type: ignore[attr-defined]

    def chay(self) -> None:
        if self.dang_chay:
            return
        chon = [m for m, v in self.v_chon.items() if v.get()]
        if not chon:
            messagebox.showwarning("Chưa chọn", "Hãy chọn ít nhất một yêu cầu.")
            return
        if not self.kiem_tra_input():
            messagebox.showerror("Input không hợp lệ", "Thư mục input thiếu tệp/cột.")
            return
        try:
            core.tim_dbt()
        except FileNotFoundError as e:
            messagebox.showerror("Thiếu dbt", str(e))
            return

        self.dang_chay = True
        self.bt_chay.configure(state="disabled")
        self.bt_mo_phien.configure(state="disabled")
        self.pb.start(12)
        self.lb_tt.configure(text=f"Đang chạy {', '.join(chon)}…", foreground=XAM)
        for tv in (self.tv_kq, self.tv_ss, self.tv_loi, self.tv_sd, self.tv_tt, self.tv_qh,
                   self.tv_ng, self.tv_cs, self.tv_db):
            self._xoa(tv)
        for lb in (self.lb_doi_soat, self.lb_mh, self.lb_db):
            lb.configure(text="")
        self.bt_so_do.configure(state="disabled")
        self.txt.delete("1.0", "end")
        self.nb.select(len(self.nb.tabs()) - 1)

        inp, out = Path(self.v_input.get()), Path(self.v_output.get())

        def viec() -> None:
            try:
                phien, kq = core.chay(inp, out, chon, lambda s: self.q.put(("log", s)))
                self.q.put(("xong", (phien, kq)))
            except Exception as e:  # noqa: BLE001
                self.q.put(("log", traceback.format_exc()))
                self.q.put(("loi", str(e)))

        threading.Thread(target=viec, daemon=True).start()

    # ------------------------------------------------------------ cập nhật từ luồng nền
    def _doc_queue(self) -> None:
        try:
            while True:
                loai, data = self.q.get_nowait()
                if loai == "log":
                    self._ghi_log(data)
                elif loai == "xong":
                    self._hien_ket_qua(*data)
                elif loai == "loi":
                    self._ket_thuc()
                    self.lb_tt.configure(text="✖ Lỗi: " + data, foreground=DO)
                    messagebox.showerror("Lỗi", data)
        except queue.Empty:
            pass
        self.after(100, self._doc_queue)

    def _ghi_log(self, s: str) -> None:
        tag = ()
        if "PASS" in s or "OK created" in s or "ĐẠT" in s and "KHÔNG" not in s:
            tag = ("dat",)
        if "ERROR" in s or "FAIL" in s or "KHÔNG ĐẠT" in s or "Traceback" in s:
            tag = ("loi",)
        if s.startswith("#####") or s.startswith("=====") or s.startswith("\n#####"):
            tag = ("muc",)
        self.txt.insert("end", s + "\n", tag)
        self.txt.see("end")

    def _ket_thuc(self) -> None:
        self.dang_chay = False
        self.pb.stop()
        self.bt_chay.configure(state="normal")

    def _hien_ket_qua(self, phien: Path, ds: list) -> None:
        self._ket_thuc()
        self.phien_cuoi = phien
        self.bt_mo_phien.configure(state="normal")
        tat_ca = all(k.dat for k in ds)
        self.lb_tt.configure(
            text=("✔ TẤT CẢ ĐẠT" if tat_ca else "✖ CÓ YÊU CẦU KHÔNG ĐẠT")
            + f"  —  kết quả: {phien.parent.name}\\{phien.name}",
            foreground=XANH if tat_ca else DO)

        for k in ds:
            self.tv_kq.insert("", "end", values=(k.ma, MO_TA.get(k.ma, k.ten), "✔ ĐẠT" if k.dat else "✖ KHÔNG ĐẠT",
                                                 " · ".join(k.tom_tat)),
                              tags=("dat" if k.dat else "loi",))
            if k.ma == "FR-05":
                for r in k.so_sanh:
                    self.tv_ss.insert("", "end", values=(
                        r["bang"], r["so_dong_lan_1"], r["so_dong_lan_2"], r["so_dong"],
                        r["noi_dung_md5"], r["ket_qua"]),
                        tags=("dat" if r["ket_qua"] == "ĐẠT" else "loi",))
            if k.ma == "FR-06":
                for r in k.bang_loi:
                    self.tv_loi.insert("", "end", values=tuple(r.values()))
                self.lb_doi_soat.configure(
                    text="Đối soát:  " + "   |   ".join(
                        f"{d['bang_nguon']}: {d['so_dong_nguon']} nguồn = {d['so_dong_fct']} fact"
                        f" + {d['so_dong_loi']} lỗi  {d['khop']}" for d in k.so_dong),
                    foreground=XANH if k.dat else DO)
            if k.ma == "FR-04":
                for r in k.so_dong:
                    self.tv_sd.insert("", "end", values=(r["bang"], r["so_dong"]))
            if k.ma == "FR-01":
                for r in k.so_dong:
                    self.tv_tt.insert("", "end", values=tuple(r.values()))
                for r in k.chi_tiet:
                    self.tv_qh.insert("", "end", values=tuple(r.values()))
                self.lb_mh.configure(text="  ·  ".join(k.tom_tat[:3]),
                                     foreground=XANH if k.dat else DO)
                self.bt_so_do.configure(state="normal")
            if k.ma == "FR-02":
                for r in k.chi_tiet:
                    self.tv_ng.insert("", "end", values=tuple(r.values()))
            if k.ma == "FR-07":
                for r in k.chi_tiet:
                    self.tv_cs.insert("", "end", values=(
                        r["ma_chi_so"], r["ten_chi_so"], r["cong_thuc"], r["cot_nguon"],
                        r["don_vi_tinh"], r["nghiem_thu"], r["so_dong"]))
            if k.ma == "FR-08":
                for r in k.chi_tiet:
                    self.tv_db.insert("", "end", values=tuple(r.values()),
                                      tags=("dat" if r["khop"] == "ĐẠT" else "loi",))
                self.lb_db.configure(text="  ·  ".join(k.tom_tat[:2]),
                                     foreground=XANH if k.dat else DO)
        self.nb.select(0)


if __name__ == "__main__":
    App().mainloop()
