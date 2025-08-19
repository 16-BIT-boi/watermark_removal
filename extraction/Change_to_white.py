# pdf_wm_remover_fixed.py
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk, ImageDraw
import fitz  # PyMuPDF
import numpy as np
import tempfile
import os
import sys

# new dependency for morphological cleanup
try:
    import cv2
except Exception:
    cv2 = None

# -------------------------
# Polygon-based pixel extractor + automatic BG/WM pick + preview removal
# Enhanced: can remove ALL watermark-colored pixels across the whole page (or region)
# with tolerance/projection/residual criteria + optional morphological cleanup.
# -------------------------

class PolygonPixelExtractor:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF/Word Pixel Extractor & Watermark Remover")
        self.root.geometry("1000x700")

        # state
        self.pdf_path = None
        self.doc = None
        self.current_page_idx = 0
        self.render_dpi = 200
        self.view_zoom = 1.0
        self.img_render = None  # PIL Image at render DPI
        self.tk_img = None
        self.temp_files = []
        self.polygon_points = []  # points in display coords (relative to displayed image)
        self.scale_to_img = (1.0, 1.0)
        self.offset = (0, 0)
        self.is_drawing = False

        # stored picks
        self.bg_color = (255,255,255)
        self.wm_color = (0,0,0)
        self.bg_count = 0
        self.wm_count = 0
        self.extracted_mask = None  # mask in image coords (255/0)

        # UI
        self._build_ui()

        # cleanup on close
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=6)
        top.pack(fill=tk.X)

        self.btn_load = ttk.Button(top, text="Open PDF", command=self.on_open)
        self.btn_load.pack(side=tk.LEFT, padx=4)

        ttk.Label(top, text="DPI:").pack(side=tk.LEFT, padx=(8,0))
        self.dpi_var = tk.StringVar(value="200")
        self.cmb_dpi = ttk.Combobox(top, width=6, state="readonly",
                                    values=["72","100","150","200","300","400","600"],
                                    textvariable=self.dpi_var)
        self.cmb_dpi.pack(side=tk.LEFT, padx=4)
        self.cmb_dpi.bind("<<ComboboxSelected>>", self.on_change_dpi)

        self.btn_prev = ttk.Button(top, text="⟨ Prev", command=self.on_prev_page, state=tk.DISABLED)
        self.btn_prev.pack(side=tk.LEFT, padx=6)
        self.lbl_page = ttk.Label(top, text="Page 0/0")
        self.lbl_page.pack(side=tk.LEFT)
        self.btn_next = ttk.Button(top, text="Next ⟩", command=self.on_next_page, state=tk.DISABLED)
        self.btn_next.pack(side=tk.LEFT, padx=6)

        # drawing controls
        sep = ttk.Separator(top, orient="vertical")
        sep.pack(side=tk.LEFT, fill=tk.Y, padx=8)

        self.btn_draw = ttk.Button(top, text="Start Drawing", command=self.on_start_drawing, state=tk.DISABLED)
        self.btn_draw.pack(side=tk.LEFT, padx=4)
        self.btn_finish = ttk.Button(top, text="Finish Region", command=self.on_finish_region, state=tk.DISABLED)
        self.btn_finish.pack(side=tk.LEFT, padx=4)
        self.btn_undo = ttk.Button(top, text="Undo Point", command=self.on_undo_point, state=tk.DISABLED)
        self.btn_undo.pack(side=tk.LEFT, padx=4)
        self.btn_clear = ttk.Button(top, text="Clear Region", command=self.on_clear_region, state=tk.DISABLED)
        self.btn_clear.pack(side=tk.LEFT, padx=4)

        sep2 = ttk.Separator(top, orient="vertical")
        sep2.pack(side=tk.LEFT, fill=tk.Y, padx=8)

        self.btn_extract = ttk.Button(top, text="Extract & Auto-pair", command=self.on_extract, state=tk.DISABLED)
        self.btn_extract.pack(side=tk.LEFT, padx=4)

        # Canvas area
        mid = ttk.Frame(self.root, padding=(6,0,6,6))
        mid.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(mid, bg="#f0f0f0")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Bindings
        self.canvas.bind("<Button-1>", self._on_canvas_click)        # add point
        self.canvas.bind("<Motion>", self._on_canvas_motion)         # rubber band
        self.canvas.bind("<Configure>", lambda e: self._redraw())

        # Mouse wheel zoom (works on Windows; Linux uses Button-4/5 above)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self._on_wheel_like(+120))  # linux scroll up
        self.canvas.bind("<Button-5>", lambda e: self._on_wheel_like(-120))  # linux scroll down

        # Status
        self.status = tk.StringVar(value="Ready")
        status_bar = ttk.Label(self.root, textvariable=self.status, anchor="w", padding=6, relief=tk.SUNKEN)
        status_bar.pack(fill=tk.X)

    # ------------- file handling -------------
    def on_open(self):
        p = filedialog.askopenfilename(
            title="Select PDF file",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if not p:
            return
        try:
            self.pdf_path = p
            self._open_pdf(p)
            self._render_page()
            self._update_nav_state()
            self.status.set("Loaded. Click 'Start Drawing' to create a polygon region.")
        except Exception as e:
            messagebox.showerror("Open failed", str(e))

    def _open_pdf(self, pdf_path):
        if self.doc:
            try: self.doc.close()
            except: pass
        self.doc = fitz.open(pdf_path)
        self.current_page_idx = 0
        self.polygon_points.clear()
        self.view_zoom = 1.0

    # navigation
    def _update_nav_state(self):
        total = len(self.doc) if self.doc else 0
        self.lbl_page.config(text=f"Page {self.current_page_idx+1}/{total}")
        st = tk.NORMAL if total > 1 else tk.DISABLED
        self.btn_prev.config(state=st)
        self.btn_next.config(state=st)
        can = tk.NORMAL if self.doc else tk.DISABLED
        self.btn_draw.config(state=can)
        self.btn_extract.config(state=can)
        self.btn_clear.config(state=can)
        self.btn_undo.config(state=can)

    def on_prev_page(self):
        if not self.doc: return
        if self.current_page_idx > 0:
            self.current_page_idx -= 1
            self.polygon_points.clear()
            self.view_zoom = 1.0
            self._render_page()
            self._update_nav_state()

    def on_next_page(self):
        if not self.doc: return
        if self.current_page_idx < len(self.doc)-1:
            self.current_page_idx += 1
            self.polygon_points.clear()
            self.view_zoom = 1.0
            self._render_page()
            self._update_nav_state()

    # DPI change
    def on_change_dpi(self, _evt=None):
        try:
            v = int(self.dpi_var.get())
            if v < 72 or v > 1200:
                raise ValueError
            self.render_dpi = v
            self._render_page()
        except Exception:
            messagebox.showerror("DPI", "Please choose DPI between 72 and 1200.")
            self.dpi_var.set(str(self.render_dpi))

    # ------------- rendering -------------
    def _render_page(self):
        if not self.doc:
            return
        page = self.doc[self.current_page_idx]
        zoom = self.render_dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        mode = "RGB" if pix.alpha == 0 else "RGBA"
        self.img_render = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
        self._redraw()
        self._update_nav_state()

    def _redraw(self):
        self.canvas.delete("all")
        if self.img_render is None:
            return

        cw = max(self.canvas.winfo_width(), 2)
        ch = max(self.canvas.winfo_height(), 2)
        iw, ih = self.img_render.size

        # Fit to canvas, then apply view zoom
        fit_scale = min(cw / iw, ch / ih)
        disp_scale = fit_scale * self.view_zoom
        disp_w, disp_h = max(1, int(iw * disp_scale)), max(1, int(ih * disp_scale))

        img_disp = self.img_render.resize((disp_w, disp_h), Image.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(img_disp)

        x0 = (cw - disp_w) // 2
        y0 = (ch - disp_h) // 2
        self.canvas.create_image(x0, y0, image=self.tk_img, anchor="nw", tags="page")

        self.scale_to_img = (iw / disp_w, ih / disp_h)
        self.offset = (x0, y0)

        # draw polygon segments
        if len(self.polygon_points) >= 1:
            # polygon_points hold display-image coords (relative to image top-left)
            # convert to absolute canvas positions by adding offset
            pts = []
            for (px, py) in self.polygon_points:
                absx = px + x0
                absy = py + y0
                pts.append((absx, absy))
            # draw lines between points
            for i in range(1, len(pts)):
                x1,y1 = pts[i-1]; x2,y2 = pts[i]
                self.canvas.create_line(x1, y1, x2, y2, fill="lime", width=2, tags="overlay")
            # draw points
            for (x,y) in pts:
                self.canvas.create_oval(x-3, y-3, x+3, y+3, fill="red", outline="", tags="overlay")

    # ------------- drawing interactions -------------
    def on_start_drawing(self):
        if self.img_render is None:
            return
        self.polygon_points.clear()
        self.is_drawing = True
        self.status.set("Drawing: left-click to add points, right-click or 'Finish Region' to close.")
        # right click finish
        self.canvas.bind("<Button-3>", self._on_finish_right_click)
        self.btn_finish.config(state=tk.NORMAL)
        self.btn_undo.config(state=tk.NORMAL)
        self.btn_clear.config(state=tk.NORMAL)

    def on_finish_region(self):
        if len(self.polygon_points) < 3:
            messagebox.showwarning("Polygon", "At least 3 points required.")
            return
        self.is_drawing = False
        self.canvas.unbind("<Button-3>")
        self.status.set("Region closed. Click 'Extract & Auto-pair' to automatically pick BG & WM.")

    def _on_finish_right_click(self, _evt):
        self.on_finish_region()

    def on_undo_point(self):
        if self.polygon_points:
            self.polygon_points.pop()
            self._redraw()

    def on_clear_region(self):
        self.polygon_points.clear()
        self._redraw()
        self.status.set("Region cleared.")

    def _on_canvas_click(self, evt):
        # compute display-image coords (relative to image top-left)
        if self.img_render is None:
            return
        x = evt.x - self.offset[0]
        y = evt.y - self.offset[1]
        # check within displayed image bounds
        disp_w = int(self.tk_img.width()) if self.tk_img else 0
        disp_h = int(self.tk_img.height()) if self.tk_img else 0
        if 0 <= x < disp_w and 0 <= y < disp_h:
            # keep display-image coords (not absolute)
            self.polygon_points.append((x, y))
            self._redraw()

    def _on_canvas_motion(self, evt):
        # rubber band line
        self.canvas.delete("temp")
        if self.img_render is None or len(self.polygon_points) == 0:
            return
        x = evt.x - self.offset[0]
        y = evt.y - self.offset[1]
        disp_w = int(self.tk_img.width()) if self.tk_img else 0
        disp_h = int(self.tk_img.height()) if self.tk_img else 0
        if 0 <= x < disp_w and 0 <= y < disp_h:
            last = self.polygon_points[-1]
            x0 = last[0] + self.offset[0]
            y0 = last[1] + self.offset[1]
            self.canvas.create_line(x0, y0, evt.x, evt.y, fill="lime", dash=(4,3), width=2, tags="temp")

    # wheel zoom
    def _on_wheel_like(self, delta):
        class E: pass
        e = E()
        e.delta = delta
        self._on_wheel(e)

    def _on_wheel(self, evt):
        factor = 1.1 if evt.delta > 0 else 1/1.1
        newz = max(0.2, min(5.0, self.view_zoom * factor))
        if abs(newz - self.view_zoom) > 1e-3:
            self.view_zoom = newz
            self._redraw()
            self.status.set(f"Zoom: {self.view_zoom:.2f}x")

    # ------------- extraction & automatic BG/WM selection -------------
    def on_extract(self):
        if self.img_render is None:
            messagebox.showwarning("Extract", "Load a PDF and page first.")
            return

        # Build polygon mask in render image coordinates
        iw, ih = self.img_render.size
        if len(self.polygon_points) < 3:
            # use whole image
            pts_img = [(int(px * self.scale_to_img[0]), int(py * self.scale_to_img[1]))
                        for px,py in [(0,0),(self.tk_img.width(),0),(self.tk_img.width(),self.tk_img.height()),(0,self.tk_img.height())]]
        else:
            sx, sy = self.scale_to_img
            pts_img = [(int(px * sx), int(py * sy)) for (px, py) in self.polygon_points]

        # create mask
        mask_img = Image.new("L", (iw, ih), 0)
        draw = ImageDraw.Draw(mask_img)
        draw.polygon(pts_img, fill=255)
        mask = np.array(mask_img, dtype=np.uint8)

        arr = np.array(self.img_render.convert("RGB"))  # H,W,3
        pixels = arr[mask == 255]
        if pixels.size == 0:
            messagebox.showinfo("Extract", "No pixels in selected region.")
            return

        # unique colors + counts
        unique, counts = np.unique(pixels.reshape(-1,3), axis=0, return_counts=True)
        order = np.argsort(-counts)
        unique = unique[order]; counts = counts[order]

        # auto pick background = most frequent color
        bg = unique[0].astype(int)
        bg_count = int(counts[0])
        # pick watermark color = next-most-frequent that differs sufficiently
        wm = None; wm_count = 0
        for idx in range(1, len(unique)):
            cand = unique[idx].astype(int)
            dist = np.linalg.norm(cand - bg)
            if dist > 20:  # difference threshold; tuneable
                wm = cand
                wm_count = int(counts[idx])
                break
        if wm is None:
            # fallback: choose second most frequent even if close
            if len(unique) > 1:
                wm = unique[1].astype(int)
                wm_count = int(counts[1])
            else:
                wm = bg.copy()
                wm_count = bg_count

        # store these for later
        self.bg_color = tuple(map(int, bg))
        self.wm_color = tuple(map(int, wm))
        self.bg_count = bg_count
        self.wm_count = wm_count
        self.extracted_mask = mask  # mask in image coords
        self.extracted_pixels = pixels

        # show pair dialog automatically filled
        self._show_pair_dialog_and_preview(unique, counts)

    def _show_pair_dialog_and_preview(self, unique, counts):
        # create dialog showing BG & WM swatches and preview removal button
        dlg = tk.Toplevel(self.root)
        dlg.title("Background & Watermark (auto-picked)")
        dlg.geometry("780x520")

        left = ttk.Frame(dlg, padding=8)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right = ttk.Frame(dlg, padding=8)
        right.pack(side=tk.RIGHT, fill=tk.Y)

        # allow manual override of BG and WM_on_white
        ttk.Label(left, text="Auto-detected Background (editable):").pack(anchor="w")
        bg_hex = '#%02x%02x%02x' % self.bg_color
        canvas_bg = tk.Canvas(left, width=160, height=80, bg=bg_hex, bd=1, relief=tk.SOLID)
        canvas_bg.pack(pady=(4,6))
        ttk.Label(left, text=f"RGB: {self.bg_color}   Count: {self.bg_count}").pack(anchor="w", pady=(0,6))
        ttk.Label(left, text="Edit background RGB (r,g,b):").pack(anchor="w")
        bg_entry = ttk.Entry(left)
        bg_entry.insert(0, f"{self.bg_color[0]},{self.bg_color[1]},{self.bg_color[2]}")
        bg_entry.pack(fill=tk.X, pady=(0,8))

        ttk.Label(left, text="Detected watermark-on-white composite (editable):").pack(anchor="w")
        wm_hex = '#%02x%02x%02x' % self.wm_color
        canvas_wm = tk.Canvas(left, width=160, height=80, bg=wm_hex, bd=1, relief=tk.SOLID)
        canvas_wm.pack(pady=(4,6))
        ttk.Label(left, text=f"RGB: {self.wm_color}   Count: {self.wm_count}").pack(anchor="w", pady=(0,6))
        ttk.Label(left, text="Edit wm-on-white RGB (r,g,b):").pack(anchor="w")
        wm_entry = ttk.Entry(left)
        wm_entry.insert(0, f"{self.wm_color[0]},{self.wm_color[1]},{self.wm_color[2]}")
        wm_entry.pack(fill=tk.X, pady=(0,8))

        # Detection method
        ttk.Label(right, text="Detection method:").pack(anchor="w", pady=(6,0))
        method_var = tk.StringVar(value="dist")
        ttk.Radiobutton(right, text="Color distance (recommended)", variable=method_var, value="dist").pack(anchor="w")
        ttk.Radiobutton(right, text="Projection (vector)", variable=method_var, value="proj").pack(anchor="w")

        # Color-distance tolerance (only used when method == 'dist')
        ttk.Label(right, text="Color tolerance (euclidean):").pack(anchor="w", pady=(6,0))
        dist_var = tk.IntVar(value=40)
        dist_scale = ttk.Scale(right, from_=0, to=200, orient="horizontal", variable=dist_var)
        dist_scale.pack(fill=tk.X, padx=4, pady=(0,6))

        # Projection/residual controls (when using proj)
        ttk.Label(right, text="Projection threshold (proj) :").pack(anchor="w", pady=(6,0))
        proj_var = tk.IntVar(value=10)
        proj_scale = ttk.Scale(right, from_=0, to=150, orient="horizontal", variable=proj_var)
        proj_scale.pack(fill=tk.X, padx=4, pady=(0,6))

        ttk.Label(right, text="Perpendicular residual (resid) :").pack(anchor="w", pady=(6,0))
        resid_var = tk.IntVar(value=30)
        resid_scale = ttk.Scale(right, from_=0, to=150, orient="horizontal", variable=resid_var)
        resid_scale.pack(fill=tk.X, padx=4, pady=(0,6))

        # Scope radio: region or whole page or entire PDF
        ttk.Label(right, text="Apply to:").pack(anchor="w", pady=(8,0))
        scope_var = tk.StringVar(value="region")
        ttk.Radiobutton(right, text="Selected Region", variable=scope_var, value="region").pack(anchor="w")
        ttk.Radiobutton(right, text="Whole Page", variable=scope_var, value="whole").pack(anchor="w")
        ttk.Radiobutton(right, text="Whole PDF (all pages)", variable=scope_var, value="all").pack(anchor="w")

        # Replacement option
        ttk.Label(right, text="Replacement color:").pack(anchor="w", pady=(8,0))
        repl_var = tk.StringVar(value="bg")
        ttk.Radiobutton(right, text="Use Background Color", variable=repl_var, value="bg").pack(anchor="w")
        ttk.Radiobutton(right, text="White", variable=repl_var, value="white").pack(anchor="w")

        # Morphological cleanup
        ttk.Label(right, text="Morphology (dilate iterations):").pack(anchor="w", pady=(8,0))
        morph_var = tk.IntVar(value=1)
        morph_scale = ttk.Scale(right, from_=0, to=8, orient="horizontal", variable=morph_var)
        morph_scale.pack(fill=tk.X, padx=4, pady=(0,6))

        status_label = ttk.Label(right, text="Preview not generated yet")
        status_label.pack(pady=(10,6))

        # Buttons
        preview_btn = ttk.Button(right, text="Preview Removal", command=lambda: self._do_preview_with_manual(
            dlg, method_var.get(), proj_var.get(), resid_var.get(), dist_var.get(), scope_var.get(),
            repl_var.get(), int(morph_var.get()), bg_entry.get(), wm_entry.get(), status_label))
        preview_btn.pack(fill=tk.X, pady=4)

        apply_btn = ttk.Button(right, text="Apply Removal", command=lambda: [self._do_apply_with_manual(
            method_var.get(), proj_var.get(), resid_var.get(), dist_var.get(), scope_var.get(),
            repl_var.get(), int(morph_var.get()), bg_entry.get(), wm_entry.get()), dlg.destroy()])
        apply_btn.pack(fill=tk.X, pady=4)

        cancel_btn = ttk.Button(right, text="Cancel", command=dlg.destroy)
        cancel_btn.pack(fill=tk.X, pady=4)

        ttk.Label(right, text="Hint: For watermark composited on white, use Color distance mode with tolerance ~20-80.").pack(pady=(8,0))

    def _parse_rgb_entry(self, s, fallback):
        """parse 'r,g,b' string -> (r,g,b) ints, fallback if parse fails"""
        try:
            parts = [int(x.strip()) for x in s.split(",")]
            if len(parts) == 3 and all(0 <= v <= 255 for v in parts):
                return tuple(parts)
        except Exception:
            pass
        return fallback

    def _compute_selection_mask_from_arr(self, arr_uint8, method, proj_thresh, resid_thresh, dist_tol, scope_mask=None, bg_override=None, wm_on_white_override=None):
        """
        arr_uint8: HxWx3 uint8 numpy array for the page image
        method: 'dist' or 'proj'
        scope_mask: optional boolean HxW mask limiting evaluation (True=allowed)
        bg_override, wm_on_white_override: optional RGB tuples to use
        returns boolean mask HxW True=selected watermark-like pixel
        """
        arr = arr_uint8.astype(float)
        H,W,_ = arr.shape
        total_pixels = H*W

        # determine bg and wm_on_white
        bg = np.array(bg_override if bg_override is not None else self.bg_color, dtype=float)
        wm_on_white = np.array(wm_on_white_override if wm_on_white_override is not None else self.wm_color, dtype=float)

        # compute flat indices to evaluate
        if scope_mask is None:
            flat_idx = np.arange(total_pixels)
        else:
            flat_idx = np.where(scope_mask.ravel() == 255)[0]

        if method == 'dist':
            # We'll simulate watermark-on-page roughly by projecting difference between wm_on_white and white onto page background.
            # Simple practical approach: use wm_on_white as the target composite color (works well for detecting watermark pixels),
            # but because the page background might be different, also compute a blended estimation of watermark over BG.
            # Build two distance checks and OR them: direct distance to wm_on_white, and distance to estimated wm_on_bg.
            flat_pixels = arr.reshape(-1,3)[flat_idx]  # N x 3
            # direct distance to wm_on_white composite
            d1 = np.linalg.norm(flat_pixels - wm_on_white, axis=1)

            # estimate wm_on_bg = bg + (wm_on_white - 255) (shift by white->bg)
            wm_on_bg_est = np.clip(bg + (wm_on_white - 255.0), 0, 255)
            d2 = np.linalg.norm(flat_pixels - wm_on_bg_est, axis=1)

            # choose tolerance on d1 or d2
            sel = (d1 <= float(dist_tol)) | (d2 <= float(dist_tol))
            sel_flat_mask = np.zeros(total_pixels, dtype=bool)
            sel_flat_mask[flat_idx[sel]] = True
            return sel_flat_mask.reshape(H, W)

        # projection method (original logic)
        bgv = np.array(bg, dtype=float)
        wmv = np.array(wm_on_white, dtype=float)
        D = wmv - bgv
        Dnorm = np.linalg.norm(D) + 1e-9
        v = D / Dnorm

        flat_pixels = arr.reshape(-1,3)[flat_idx]
        delta = flat_pixels - bgv
        proj = delta.dot(v)
        perp = np.linalg.norm(delta - np.outer(proj, v), axis=1)

        selected = (proj > proj_thresh) & (perp < resid_thresh)
        sel_flat_mask = np.zeros(total_pixels, dtype=bool)
        sel_flat_mask[flat_idx[selected]] = True
        return sel_flat_mask.reshape(H, W)

    def _compute_selection_mask(self, proj_thresh, resid_thresh, scope):
        """
        Backward-compatible wrapper used by older UI code: uses projection method.
        Returns boolean 2D mask (H x W) where True = pixel selected as watermark-like
        If scope == 'region', only considers pixels inside self.extracted_mask.
        If scope == 'whole', considers full page.
        """
        arr = np.array(self.img_render.convert("RGB"), dtype=float)
        H,W,_ = arr.shape

        bg = np.array(self.bg_color, dtype=float)
        wm = np.array(self.wm_color, dtype=float)
        D = wm - bg
        Dnorm = np.linalg.norm(D) + 1e-9
        v = D / Dnorm

        if scope == 'region' and self.extracted_mask is not None:
            flat_idx = np.where(self.extracted_mask.ravel() == 255)[0]
        else:
            flat_idx = np.arange(H*W)

        flat_pixels = arr.reshape(-1,3)[flat_idx]
        delta = flat_pixels - bg
        proj = delta.dot(v)
        perp = np.linalg.norm(delta - np.outer(proj, v), axis=1)

        selected = (proj > proj_thresh) & (perp < resid_thresh)

        sel_flat_mask = np.zeros(H*W, dtype=bool)
        sel_flat_mask[flat_idx[selected]] = True
        sel_mask2d = sel_flat_mask.reshape(H, W)

        return sel_mask2d

    def _apply_morphology(self, sel_mask2d, iterations=1):
        if iterations <= 0 or cv2 is None:
            return sel_mask2d
        m = (sel_mask2d.astype('uint8') * 255)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
        m = cv2.dilate(m, k, iterations=iterations)
        return (m > 0)

    def _do_preview_with_manual(self, parent_dialog, method, proj_thresh, resid_thresh, dist_tol, scope, repl_mode, morph_iter, bg_entry_str, wm_entry_str, status_label):
        # parse user-provided rgb strings
        bg_override = self._parse_rgb_entry(bg_entry_str, self.bg_color)
        wm_override = self._parse_rgb_entry(wm_entry_str, self.wm_color)

        arr = np.array(self.img_render.convert("RGB"), dtype=np.uint8)
        H,W,_ = arr.shape

        # scope mask: if region only, use self.extracted_mask, else None
        scope_mask = None
        if scope == 'region' and self.extracted_mask is not None:
            scope_mask = self.extracted_mask

        sel_mask2d = self._compute_selection_mask_from_arr(arr, method, proj_thresh, resid_thresh, dist_tol,
                                                          scope_mask=scope_mask, bg_override=bg_override, wm_on_white_override=wm_override)
        # morphology
        sel_mask2d = self._apply_morphology(sel_mask2d, iterations=morph_iter)

        preview_arr = arr.copy()
        repl = np.array([255,255,255], dtype=np.uint8) if repl_mode == 'white' else np.array(bg_override, dtype=np.uint8)
        preview_arr[sel_mask2d] = repl
        preview_img = Image.fromarray(preview_arr)

        # show side-by-side preview
        pv = tk.Toplevel(self.root)
        pv.title("Preview: Original (left) vs Removal Preview (right)")
        pv.geometry("1000x600")
        frame = ttk.Frame(pv); frame.pack(fill=tk.BOTH, expand=True)
        left_canvas = tk.Canvas(frame, bg="black"); left_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_canvas = tk.Canvas(frame, bg="black"); right_canvas.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        maxw, maxh = 480, 560
        orig_thumb = self.img_render.copy(); orig_thumb.thumbnail((maxw, maxh), Image.LANCZOS)
        prev_thumb = preview_img.copy(); prev_thumb.thumbnail((maxw, maxh), Image.LANCZOS)
        left_tk = ImageTk.PhotoImage(orig_thumb); right_tk = ImageTk.PhotoImage(prev_thumb)
        left_canvas.orig_img = left_tk; right_canvas.prev_img = right_tk
        left_canvas.create_image(0, 0, anchor="nw", image=left_tk)
        right_canvas.create_image(0, 0, anchor="nw", image=right_tk)
        status_label.config(text=f"Preview: {int(sel_mask2d.sum())} pixels marked as watermark (using manual BG/Wm samples)")

    def _do_apply_with_manual(self, method, proj_thresh, resid_thresh, dist_tol, scope, repl_mode, morph_iter, bg_entry_str, wm_entry_str):
        # parse user-provided rgb strings
        bg_override = self._parse_rgb_entry(bg_entry_str, self.bg_color)
        wm_override = self._parse_rgb_entry(wm_entry_str, self.wm_color)

        # if user chose 'all' pages -> process entire PDF
        if scope == 'all':
            out_pdf = self.apply_to_all_pages(bg_override, wm_override, method, proj_thresh, resid_thresh, dist_tol, morph_iter, repl_mode)
            messagebox.showinfo("Saved", f"Cleaned PDF saved as:\n{out_pdf}")
            return

        # otherwise process current page only
        arr = np.array(self.img_render.convert("RGB"), dtype=np.uint8)
        scope_mask = None
        if scope == 'region' and self.extracted_mask is not None:
            scope_mask = self.extracted_mask

        sel_mask2d = self._compute_selection_mask_from_arr(arr, method, proj_thresh, resid_thresh, dist_tol,
                                                          scope_mask=scope_mask, bg_override=bg_override, wm_on_white_override=wm_override)
        sel_mask2d = self._apply_morphology(sel_mask2d, iterations=morph_iter)
        arr[sel_mask2d] = np.array([255,255,255], dtype=np.uint8) if repl_mode == 'white' else np.array(bg_override, dtype=np.uint8)
        self.img_render = Image.fromarray(arr)
        self._redraw()
        self.status.set(f"Applied removal: {int(sel_mask2d.sum())} pixels changed on page {self.current_page_idx+1}")

    def apply_to_all_pages(self, bg_rgb, wm_on_white_rgb, method, proj_thresh, resid_thresh, dist_tol, morph_iter, repl_mode):
        """
        Process all pages of self.doc, perform detection using samples provided,
        replace pixels, and save a cleaned PDF next to original file.
        Returns output_pdf_path.
        """
        if not self.doc or not self.pdf_path:
            raise RuntimeError("No document loaded")

        cleaned_images = []
        orig_dpi = self.render_dpi
        for p_idx in range(len(self.doc)):
            # render page
            page = self.doc[p_idx]
            zoom = orig_dpi / 72.0
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            mode = "RGB" if pix.alpha == 0 else "RGBA"
            pil_img = Image.frombytes(mode, (pix.width, pix.height), pix.samples).convert("RGB")
            arr = np.array(pil_img, dtype=np.uint8)

            # no region mask when doing whole-doc processing
            sel_mask2d = self._compute_selection_mask_from_arr(arr, method, proj_thresh, resid_thresh, dist_tol,
                                                              scope_mask=None, bg_override=bg_rgb, wm_on_white_override=wm_on_white_rgb)
            sel_mask2d = self._apply_morphology(sel_mask2d, iterations=morph_iter)

            # apply replacement
            repl = np.array([255,255,255], dtype=np.uint8) if repl_mode == 'white' else np.array(bg_rgb, dtype=np.uint8)
            arr[sel_mask2d] = repl
            cleaned_images.append(Image.fromarray(arr))

            # update status for UI feedback
            self.status.set(f"Processed page {p_idx+1}/{len(self.doc)}")
            # ensure UI updates
            self.root.update_idletasks()

        # save images as a single PDF using Pillow
        out_path = os.path.splitext(self.pdf_path)[0] + "_cleaned.pdf"
        if cleaned_images:
            first, rest = cleaned_images[0], cleaned_images[1:]
            first.save(out_path, "PDF", save_all=True, append_images=rest, quality=95)
        return out_path

    # cleanup
    def _on_close(self):
        self._cleanup()
        self.root.destroy()

    def _cleanup(self):
        try:
            if self.doc:
                self.doc.close()
        except:
            pass
        for p in self.temp_files:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except:
                pass

# ----------------- run -----------------
if __name__ == "__main__":
    # quick dependency check
    missing = []
    try:
        import fitz
    except Exception:
        missing.append("pymupdf")
    try:
        from PIL import Image
    except Exception:
        missing.append("pillow")
    try:
        import numpy as _np
    except Exception:
        missing.append("numpy")
    if cv2 is None:
        missing.append("opencv-python (optional but recommended for morphology)")
    if missing:
        print("Missing packages:", missing)
        print("Install: pip install pymupdf pillow numpy opencv-python")
        sys.exit(1)

    root = tk.Tk()
    app = PolygonPixelExtractor(root)
    root.mainloop()
