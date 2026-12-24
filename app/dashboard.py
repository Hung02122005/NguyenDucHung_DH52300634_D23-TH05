from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kho_core as core  # noqa: E402

NGUON = core.DB          # cùng file kho pipeline ghi (FR-09)
TOAN_TRUONG = "Toàn trường"
XANH, XAM, NEN, VIEN = "#1a73e8", "#5f6368", "#ffffff", "#dadce0"


def dinh_dang(v, dv: str) -> str:
    if v is None:
        return "—"
    s = f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}"
    return f"{s} {'%' if dv == '%' else ''}".strip()


class Dashboard(tk.Toplevel):
    def __init__(self, master: tk.Misc | None = None) -> None:
        super().__init__(master)
        self.title("Dashboard chỉ số kiểm định — đọc từ kho (chỉ đọc)")
        self.geometry("1180x800")
        self.minsize(980, 680)
        self.configure(bg="#f1f3f4")
        self.du_lieu: list[dict] = []
        self.chon_ma: str | None = None
        self.nganh: list[tuple[str, str, str]] = []
        self._dung()
        self.tai_bo_loc()

    # ------------------------------------------------------------ giao diện
    def _dung(self) -> None:
        dau = tk.Frame(self, bg="#f1f3f4")
        dau.pack(fill="x", padx=16, pady=(12, 4))
        tk.Label(dau, text="Chỉ số kiểm định chất lượng", font=("Segoe UI", 16, "bold"),
                 bg="#f1f3f4").pack(anchor="w")
        tk.Label(dau, text=f"Nguồn: {NGUON}  ·  bảng core.fct_chi_so  ·  kết nối CHỈ ĐỌC",
                 font=("Segoe UI", 9), fg=XAM, bg="#f1f3f4").pack(anchor="w")

        loc = tk.Frame(self, bg="#f1f3f4")
        loc.pack(fill="x", padx=16, pady=6)
        tk.Label(loc, text="Năm học", bg="#f1f3f4", font=("Segoe UI", 10)).pack(side="left")
        self.cb_nam = ttk.Combobox(loc, state="readonly", width=14)
        self.cb_nam.pack(side="left", padx=(6, 18))
        tk.Label(loc, text="Ngành", bg="#f1f3f4", font=("Segoe UI", 10)).pack(side="left")
        self.cb_nganh = ttk.Combobox(loc, state="readonly", width=34)
        self.cb_nganh.pack(side="left", padx=6)
        ttk.Button(loc, text="⟳ Làm mới từ kho", command=self.tai_bo_loc).pack(side="left", padx=12)
        self.lb_tt = tk.Label(loc, text="", fg=XAM, bg="#f1f3f4", font=("Segoe UI", 9))
        self.lb_tt.pack(side="left")
        self.cb_nam.bind("<<ComboboxSelected>>", lambda e: self.ve())
        self.cb_nganh.bind("<<ComboboxSelected>>", lambda e: self.ve())

        self.lb_m10 = tk.Label(self, text="", fg=XAM, bg="#f1f3f4", font=("Segoe UI", 9),
                               anchor="w", justify="left")
        self.lb_m10.pack(side="bottom", fill="x", padx=16, pady=(0, 8))

        self.luoi = tk.Frame(self, bg="#f1f3f4")
        self.luoi.pack(fill="x", padx=12)
        for i in range(3):
            self.luoi.columnconfigure(i, weight=1, uniform="o")

        duoi = tk.Frame(self, bg="#f1f3f4")
        duoi.pack(fill="both", expand=True, padx=16, pady=(6, 12))
        duoi.columnconfigure(0, weight=3)
        duoi.columnconfigure(1, weight=2)
        duoi.rowconfigure(0, weight=1)

        k1 = tk.Frame(duoi, bg=NEN, highlightbackground=VIEN, highlightthickness=1)
        k1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lb_bd = tk.Label(k1, text="", font=("Segoe UI", 10, "bold"), bg=NEN, anchor="w")
        self.lb_bd.pack(fill="x", padx=10, pady=(8, 0))
        self.cv = tk.Canvas(k1, bg=NEN, highlightthickness=0, height=160)
        self.cv.pack(fill="both", expand=True, padx=10, pady=8)
        self.cv.bind("<Configure>", lambda e: self.ve_bieu_do())

        k2 = tk.Frame(duoi, bg=NEN, highlightbackground=VIEN, highlightthickness=1)
        k2.grid(row=0, column=1, sticky="nsew")
        tk.Label(k2, text="Công thức (NFR-04)", font=("Segoe UI", 10, "bold"), bg=NEN,
                 anchor="w").pack(fill="x", padx=10, pady=(8, 0))
        self.lb_ct = tk.Label(k2, text="Bấm vào một chỉ số để xem công thức.", bg=NEN,
                              justify="left", anchor="nw", wraplength=420,
                              font=("Segoe UI", 9))
        self.lb_ct.pack(fill="both", expand=True, padx=10, pady=8)


    # ------------------------------------------------------------ dữ liệu
    def tai_bo_loc(self) -> None:
        if not NGUON.exists():
            messagebox.showwarning("Chưa có kho", "Chưa có file kho. Hãy chạy pipeline (FR-04) "
                                   "trong app trước.", parent=self)
            return
        try:
            nam = core.dash_nam_hoc()
            self.nganh = core.dash_nganh()
            m10 = core.dash_khong_nghiem_thu()
        except Exception as e:  # noqa: BLE001 — kho đang được pipeline ghi
            messagebox.showerror("Không đọc được kho", str(e), parent=self)
            return
        self.cb_nam.configure(values=nam)
        if self.cb_nam.get() not in nam:
            self.cb_nam.set(nam[-2] if len(nam) > 1 else nam[-1])
        ds = [TOAN_TRUONG] + [f"{m} · {t}" for m, t, _ in self.nganh]
        self.cb_nganh.configure(values=ds)
        if self.cb_nganh.get() not in ds:
            self.cb_nganh.set(TOAN_TRUONG)
        self.lb_m10.configure(text="Không đưa vào nghiệm thu: " + "; ".join(
            f"{d['ma_chi_so']} {d['ten_chi_so']} — {d['ly_do_khong_nghiem_thu']}" for d in m10)
            if m10 else "")
        self.ve()

    def ma_nganh(self) -> str | None:
        v = self.cb_nganh.get()
        return None if v == TOAN_TRUONG else v.split(" · ")[0]

    def ve(self) -> None:
        try:
            self.du_lieu = core.dash_gia_tri(self.cb_nam.get(), self.ma_nganh())
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Không đọc được kho", str(e), parent=self)
            return
        for w in self.luoi.winfo_children():
            w.destroy()
        for i, d in enumerate(self.du_lieu):
            self._o(d, i // 3, i % 3)
        self.lb_tt.configure(text=f"{len(self.du_lieu)} chỉ số · đọc lúc "
                                  f"{core.dt.datetime.now():%H:%M:%S}")
        if self.chon_ma not in [d["ma_chi_so"] for d in self.du_lieu]:
            self.chon_ma = self.du_lieu[0]["ma_chi_so"] if self.du_lieu else None
        self.hien_cong_thuc()
        self.ve_bieu_do()

    def _o(self, d: dict, r: int, c: int) -> None:
        chon = d["ma_chi_so"] == self.chon_ma
        o = tk.Frame(self.luoi, bg=NEN, highlightthickness=2 if chon else 1,
                     highlightbackground=XANH if chon else VIEN, cursor="hand2")
        o.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)
        nhan = [
            tk.Label(o, text=f"{d['ma_chi_so']} · {d['ten_chi_so']}", bg=NEN, fg=XAM,
                     font=("Segoe UI", 9), anchor="w", wraplength=330, justify="left"),
            tk.Label(o, text=dinh_dang(d["gia_tri"], d["don_vi_tinh"]), bg=NEN,
                     font=("Segoe UI", 20, "bold"), anchor="w"),
            tk.Label(o, text=(f"{d['don_vi_tinh'] if d['don_vi_tinh'] != '%' else 'tỷ lệ %'}"
                              f"  ·  {d['ten_chieu'] or 'không có số liệu'}"
                              f"  ·  {d['nam_hoc'] or ''}"),
                     bg=NEN, fg=XAM, font=("Segoe UI", 8), anchor="w"),
        ]
        for w in nhan:
            w.pack(fill="x", padx=10, pady=(4, 0))
        nhan[-1].pack_configure(pady=(0, 8))
        for w in [o, *nhan]:
            w.bind("<Button-1>", lambda e, m=d["ma_chi_so"]: self.chon(m))

    def chon(self, ma: str) -> None:
        self.chon_ma = ma
        self.ve()

    def _dang_chon(self) -> dict | None:
        return next((d for d in self.du_lieu if d["ma_chi_so"] == self.chon_ma), None)

    def hien_cong_thuc(self) -> None:
        d = self._dang_chon()
        if not d:
            return
        nguon = (f"core.fct_chi_so ({d['ma_chi_so']}, {d['nam_hoc']}, {d['chieu']} "
                 f"{d['ma_chieu']})") if d["chieu"] else "(không có dòng)"
        self.lb_ct.configure(text=(
            f"{d['ma_chi_so']} — {d['ten_chi_so']}\n\n"
            f"Công thức:  {d['cong_thuc']}\n"
            f"Cột nguồn:  {d['cot_nguon']}\n"
            f"Đơn vị tính:  {d['don_vi_tinh']}\n"
            f"Phạm vi:  {d['ten_chieu'] or '—'}  ({d['chieu'] or '—'})\n"
            f"Giá trị:  {dinh_dang(d['gia_tri'], d['don_vi_tinh'])}\n"
            f"Dòng dữ liệu gốc:  {nguon}"))

    def ve_bieu_do(self) -> None:
        cv = self.cv
        cv.delete("all")
        d = self._dang_chon()
        if not d or not d["chieu"]:
            self.lb_bd.configure(text="")
            return
        try:
            chuoi = core.dash_chuoi(d["ma_chi_so"], d["chieu"], d["ma_chieu"])
        except Exception:  # noqa: BLE001
            return
        self.lb_bd.configure(text=f"{d['ma_chi_so']} {d['ten_chi_so']} — {d['ten_chieu']} "
                                  f"theo năm học")
        w, h = max(cv.winfo_width(), 300), max(cv.winfo_height(), 160)
        if not chuoi:
            return
        lon = max(v for _, v in chuoi) or 1
        n = len(chuoi)
        rong = min(110, (w - 40) / n * 0.6)
        for i, (k, v) in enumerate(chuoi):
            x = 30 + (i + 0.5) * (w - 40) / n
            cao = (h - 60) * v / lon
            mau = XANH if k == d["nam_hoc"] else "#a8c7fa"
            cv.create_rectangle(x - rong / 2, h - 30 - cao, x + rong / 2, h - 30, fill=mau,
                                outline="")
            cv.create_text(x, h - 40 - cao, text=dinh_dang(v, d["don_vi_tinh"]),
                           font=("Segoe UI", 9, "bold"))
            cv.create_text(x, h - 14, text=k, font=("Segoe UI", 9), fill=XAM)
        cv.create_line(20, h - 30, w - 10, h - 30, fill=VIEN)


def main() -> None:
    goc = tk.Tk()
    goc.withdraw()
    db = Dashboard(goc)
    db.protocol("WM_DELETE_WINDOW", goc.destroy)
    goc.mainloop()


if __name__ == "__main__":
    main()
