# app_estadistica_sprint.py
# Calculadora estadística con interfaz (Tkinter)
# - Soporta datos crudos O tabla agrupada (CSV li,ls,fi)
# - Tabla de frecuencias, medidas (agrupadas) y visualización
# - Incluye: Q1–Q3, D1–D9, P10,P25,P50,P75,P90
# - Apartado para calcular Q/D/P arbitrario y Q(k/m) (cuantil general)

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import math, statistics as stats
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# -------------------- Utilidades generales --------------------

def parse_numbers(text: str):
    raw = text.replace("\n", " ").replace(",", " ").split()
    data = []
    for tok in raw:
        try: data.append(float(tok))
        except: pass
    if not data: raise ValueError("No se encontraron números válidos.")
    return sorted(data)

def parse_grouped_csv(text: str):
    rows=[]
    for ln in text.strip().splitlines():
        parts=[p.strip() for p in ln.split(",")]
        if len(parts)>=3:
            try:
                li=float(parts[0]); ls=float(parts[1]); fi=int(float(parts[2]))
                if ls<=li or fi<0: continue
                rows.append((li,ls,fi))
            except: pass
    return rows

def expand_midpoints(rows):
    data=[]
    for li,ls,fi in rows:
        mid=(li+ls)/2.0
        data.extend([mid]*int(fi))
    return sorted(data)

def sturges_classes(n:int)->int:
    return max(1, int(round(1 + 3.322 * math.log10(n))))

def build_classes_from_raw(data, k=None, width=None):
    x_min, x_max = min(data), max(data)
    n=len(data)
    if width and width>0: k=max(1, int(math.ceil((x_max-x_min)/width)))
    elif not k or k<1: k=sturges_classes(n)
    width = (x_max-x_min)/k if not width else float(width)
    if width==0: width=1.0
    start=x_min
    edges=[start+i*width for i in range(k+1)]
    edges[-1]=max(edges[-1], x_max+1e-9)
    fi=[0]*k
    for x in data:
        idx=min(k-1, int((x-edges[0])//width))
        idx=max(0, min(idx, k-1))
        fi[idx]+=1
    intervals=[(edges[i],edges[i+1]) for i in range(k)]
    Fi=[]; acc=0
    for f in fi: acc+=f; Fi.append(acc)
    fri=[f/n for f in fi]
    Fri=[]; racc=0.0
    for fr in fri: racc+=fr; Fri.append(racc)
    return edges, intervals, fi, Fi, fri, Fri

def build_table_from_grouped(rows):
    intervals=[(li,ls) for li,ls,_ in rows]
    fi=[fi for _,_,fi in rows]
    n=sum(fi)
    Fi=[]; acc=0
    for f in fi: acc+=f; Fi.append(acc)
    fri=[f/n for f in fi]
    Fri=[]; racc=0.0
    for fr in fri: racc+=fr; Fri.append(racc)
    edges=[rows[0][0]] + [ls for _,ls,_ in rows]
    return edges, intervals, fi, Fi, fri, Fri, n

def grouped_quantile(intervals, fi, Fi, p):
    """Cuantil agrupado general: p en [0,1]. Q = Li + ((p*n - Fi-1)/fi)*A"""
    n=Fi[-1]; pos=p*n; prev=0
    for i,(li,ls) in enumerate(intervals):
        if Fi[i]>=pos:
            A=ls-li
            return li + ((pos-prev)/fi[i])*A if fi[i]>0 else (li+ls)/2
        prev=Fi[i]
    li,ls=intervals[-1]; A=ls-li
    return li + ((pos-(Fi[-2] if len(Fi)>1 else 0))/fi[-1])*A if fi[-1]>0 else (li+ls)/2

def grouped_mode_czuber(intervals, fi):
    m=int(np.argmax(fi)); li,ls=intervals[m]; A=ls-li
    fm=fi[m]; fp=fi[m-1] if m>0 else 0; fn=fi[m+1] if m+1<len(fi) else 0
    d1=fm-fp; d2=fm-fn
    return li + A/2 if (d1+d2)==0 else li + (d1/(d1+d2))*A

# -------------------- Interfaz --------------------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Calculadora Estadística - Sprint")
        self.geometry("1020x760"); self.minsize(920,700)
        self._build_ui()
        # almacenamos último procesamiento para consultas Q/D/P
        self.last = {"intervals":None,"fi":None,"Fi":None,"data":None,"grouped":None}

    def _build_ui(self):
        nb=ttk.Notebook(self); nb.pack(fill="both",expand=True,padx=8,pady=8)
        self.tab_input=ttk.Frame(nb); self.tab_table=ttk.Frame(nb)
        self.tab_stats=ttk.Frame(nb); self.tab_plots=ttk.Frame(nb)
        nb.add(self.tab_input,text="1) Interfaz / Entrada")
        nb.add(self.tab_table,text="2) Tabla de Frecuencias")
        nb.add(self.tab_stats,text="3) Medidas")
        nb.add(self.tab_plots,text="4) Visualización")

        # Entrada
        f=ttk.Frame(self.tab_input,padding=10); f.pack(fill="both",expand=True)
        ttk.Label(f,text="Pega datos crudos O tabla 'li,ls,fi' (una fila por línea):").pack(anchor="w")
        self.txt=scrolledtext.ScrolledText(f,height=10,font=("Consolas",10)); self.txt.pack(fill="x",pady=6)
        self.txt.insert("1.0","20,30,20\n30,40,35\n40,50,50\n50,60,49\n60,70,25\n70,80,15\n80,90,6")
        opt=ttk.Frame(f); opt.pack(fill="x",pady=6)
        self.use_width=tk.BooleanVar(value=False)
        ttk.Checkbutton(opt,text="Usar ancho fijo (en datos crudos)",variable=self.use_width).pack(side="left")
        ttk.Label(opt,text="Ancho:").pack(side="left"); self.ent_w=ttk.Entry(opt,width=8); self.ent_w.insert(0,"10"); self.ent_w.pack(side="left",padx=4)
        ttk.Label(opt,text="# Clases:").pack(side="left"); self.ent_k=ttk.Entry(opt,width=8); self.ent_k.pack(side="left",padx=4)
        btns=ttk.Frame(f); btns.pack(fill="x",pady=8)
        ttk.Button(btns,text="Procesar",command=self.process).pack(side="left")
        ttk.Button(btns,text="Limpiar",command=self.clear_all).pack(side="left",padx=6)
        self.lbl=ttk.Label(f,text="Listo.",foreground="#444"); self.lbl.pack(anchor="w",pady=(8,0))

        # Tabla
        self.tree=ttk.Treeview(self.tab_table,columns=("li","ls","fi","Fi","fri","Fri"),show="headings",height=18)
        for c,w,t in [("li",100,"Límite Inf (li)"),("ls",100,"Límite Sup (ls)"),
                      ("fi",80,"fi"),("Fi",80,"Fi"),("fri",100,"fr i"),("Fri",100,"Fr i")]:
            self.tree.heading(c,text=t); self.tree.column(c,width=w,anchor="e")
        self.tree.pack(fill="both",expand=True,padx=10,pady=10)

        # Medidas
        top_stats = ttk.Frame(self.tab_stats, padding=8); top_stats.pack(fill="x")
        ttk.Label(top_stats, text="Medida puntual (Q/D/P o cuantil general Q(k/m))").grid(row=0, column=0, columnspan=6, sticky="w", pady=(0,6))
        ttk.Label(top_stats, text="Tipo:").grid(row=1, column=0, sticky="e")
        self.cmb_tipo = ttk.Combobox(top_stats, values=["Q","D","P"], width=5, state="readonly")
        self.cmb_tipo.set("Q"); self.cmb_tipo.grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(top_stats, text="k:").grid(row=1, column=2, sticky="e")
        self.ent_kq = ttk.Entry(top_stats, width=6); self.ent_kq.insert(0,"1"); self.ent_kq.grid(row=1, column=3, sticky="w", padx=4)
        ttk.Label(top_stats, text="m (opcional para Q(k/m)):").grid(row=1, column=4, sticky="e")
        self.ent_mq = ttk.Entry(top_stats, width=8); self.ent_mq.insert(0,""); self.ent_mq.grid(row=1, column=5, sticky="w", padx=4)
        ttk.Button(top_stats, text="Calcular medida", command=self.calc_custom).grid(row=1, column=6, padx=10)

        self.out=scrolledtext.ScrolledText(self.tab_stats,height=28,font=("Consolas",11))
        self.out.pack(fill="both",expand=True,padx=10,pady=10); self.out.config(state="disabled")

        # Gráficos
        fr=ttk.Frame(self.tab_plots,padding=10); fr.pack(fill="both",expand=True)
        self.fig=Figure(figsize=(8,4),dpi=100)
        self.ax1=self.fig.add_subplot(1,2,1); self.ax2=self.fig.add_subplot(1,2,2)
        self.canvas=FigureCanvasTkAgg(self.fig,master=fr); self.canvas.get_tk_widget().pack(fill="both",expand=True)
        ttk.Label(fr,text="Histograma (izq.) y Boxplot (der.)").pack(pady=6)

    def clear_all(self):
        self.txt.delete("1.0",tk.END); self.tree.delete(*self.tree.get_children())
        self._set_out(""); self.ax1.clear(); self.ax2.clear(); self.canvas.draw(); self.lbl.config(text="Limpio.")
        self.last = {"intervals":None,"fi":None,"Fi":None,"data":None,"grouped":None}

    def _set_out(self,text):
        self.out.config(state="normal"); self.out.delete("1.0",tk.END); self.out.insert(tk.END,text); self.out.config(state="disabled")

    def process(self):
        try:
            raw=self.txt.get("1.0",tk.END)
            grouped_rows=parse_grouped_csv(raw)

            if grouped_rows:
                edges, intervals, fi, Fi, fri, Fri, n = build_table_from_grouped(grouped_rows)
                data = expand_midpoints(grouped_rows)          # para gráficos
                grouped = True
            else:
                data = parse_numbers(raw); n=len(data)
                w=float(self.ent_w.get()) if self.use_width.get() else None
                k=int(self.ent_k.get()) if self.ent_k.get().strip() else None
                edges, intervals, fi, Fi, fri, Fri = build_classes_from_raw(data,k,w)
                grouped = False

            # Rellena tabla
            self.tree.delete(*self.tree.get_children())
            for (li,ls), f, Fa, fr, Fr in zip(intervals, fi, Fi, fri, Fri):
                self.tree.insert("", "end", values=(f"{li:.2f}",f"{ls:.2f}",f"{f}",f"{Fa}",f"{fr:.4f}",f"{Fr:.4f}"))

            # ---- Medidas AGRUPADAS base (fórmulas) ----
            g_q1 = grouped_quantile(intervals,fi,Fi,0.25)
            g_q2 = grouped_quantile(intervals,fi,Fi,0.50)
            g_q3 = grouped_quantile(intervals,fi,Fi,0.75)
            g_mode = grouped_mode_czuber(intervals,fi)
            mids=[(li+ls)/2 for li,ls in intervals]
            g_mean = sum(m*f for m,f in zip(mids,fi))/sum(fi)

            # ---- Medidas de dispersión ----
            n = sum(fi)
            g_range = max(mids) - min(mids)
            g_var = sum(((m - g_mean) ** 2) * f for m, f in zip(mids, fi)) / n
            g_std = math.sqrt(g_var)
            g_cv = (g_std / g_mean * 100) if g_mean != 0 else float("nan")
            g_iqr = g_q3 - g_q1

            # Deciles y Percentiles (algunos)
            deciles = [grouped_quantile(intervals,fi,Fi,k/10) for k in range(1,10)]  # D1..D9
            P = lambda k: grouped_quantile(intervals,fi,Fi,k/100)
            percentiles = {10:P(10), 25:P(25), 50:P(50), 75:P(75), 90:P(90)}
            rango_interdec = deciles[8] - deciles[0]   # D9 - D1
            rango_interperc = percentiles[90] - percentiles[10]  # P90 - P10

            # ---- Salida base ----
            lines = []
            lines.append("=== MEDIDAS DE POSICIÓN (AGRUPADAS) ===")
            lines.append(f"Media (puntos medios) = {g_mean:.4f}")
            lines.append(f"Moda (Czuber)         = {g_mode:.4f}")
            lines.append(f"Q1={g_q1:.4f}  Q2={g_q2:.4f}  Q3={g_q3:.4f}")
            lines.append("")

            lines.append("=== MEDIDAS DE DISPERSIÓN ===")
            lines.append(f"Rango                 = {g_range:.4f}")
            lines.append(f"Varianza              = {g_var:.4f}")
            lines.append(f"Desviación estándar   = {g_std:.4f}")
            lines.append(f"Coeficiente variación = {g_cv:.2f} %")
            lines.append(f"Rango intercuartílico = {g_iqr:.4f}")
            lines.append("")

            lines.append("— Deciles (D1..D9) —")
            lines.append(", ".join([f"D{k}={deciles[k-1]:.4f}" for k in range(1,10)]))
            lines.append(f"Rango interdecílico (D9-D1) = {rango_interdec:.4f}")
            lines.append("")

            lines.append("— Percentiles —")
            lines.append("P10={:.4f}  P25={:.4f}  P50={:.4f}  P75={:.4f}  P90={:.4f}".format(
                percentiles[10], percentiles[25], percentiles[50], percentiles[75], percentiles[90]
            ))
            lines.append(f"Rango interpercentílico (P90-P10) = {rango_interperc:.4f}")
            self._set_out("\n".join(lines))

            # Gráficos
            self.ax1.clear(); self.ax1.hist(data, bins=np.array(edges), edgecolor="black")
            self.ax1.set_title("Histograma"); self.ax1.set_xlabel("Valor"); self.ax1.set_ylabel("Frecuencia")
            self.ax2.clear(); self.ax2.boxplot(data, vert=True, showmeans=True)
            self.ax2.set_title("Boxplot"); self.ax2.set_ylabel("Valor")
            self.fig.tight_layout(); self.canvas.draw()

            label_n = sum(fi) if grouped else len(data)
            self.lbl.config(text=f"Procesado: n={label_n}, clases={len(intervals)} (formato: {'agrupado' if grouped else 'crudo'})")

            # guarda para consultas personalizadas
            self.last = {"intervals":intervals,"fi":fi,"Fi":Fi,"data":data,"grouped":grouped}
        except Exception as e:
            messagebox.showerror("Error", str(e)); self.lbl.config(text="Ocurrió un error.")

    # ------ cálculo puntual Q/D/P y Q(k/m) ------
    def calc_custom(self):
        try:
            if not self.last["intervals"]:
                messagebox.showwarning("Atención","Primero pulsa 'Procesar' para construir la tabla.")
                return
            tipo = self.cmb_tipo.get().strip().upper()
            k_str = self.ent_kq.get().strip()
            m_str = self.ent_mq.get().strip()
            if not k_str: 
                messagebox.showwarning("Atención","Ingresa k."); return
            k = float(k_str)
            if k<=0: 
                messagebox.showwarning("Atención","k debe ser > 0."); return

            # decide p
            if m_str:  # cuantil general Q(k/m)
                m = float(m_str)
                if m<=0: 
                    messagebox.showwarning("Atención","m debe ser > 0."); return
                p = k/m
                etiqueta = f"Q({k:g}/{m:g})"
            else:
                if tipo=="Q": m=4
                elif tipo=="D": m=10
                elif tipo=="P": m=100
                else:
                    messagebox.showwarning("Atención","Tipo debe ser Q, D o P."); return
                if k>=m:
                    messagebox.showwarning("Atención",f"Para {tipo} usa 1 ≤ k ≤ {m-1}."); return
                p = k/m
                etiqueta = f"{tipo}{int(k) if k.is_integer() else k}"

            # clamp p
            if not (0<=p<=1):
                messagebox.showwarning("Atención","El valor p=k/m debe estar entre 0 y 1."); return

            intervals, fi, Fi = self.last["intervals"], self.last["fi"], self.last["Fi"]
            grouped = self.last["grouped"]
            data = self.last["data"]

            # calcula
            if grouped or intervals:   # usamos fórmula agrupada
                val = grouped_quantile(intervals, fi, Fi, p)
            else:                       # fallback (no debería pasar)
                val = np.quantile(data, p, method="linear")

            # muestra
            self.out.config(state="normal")
            self.out.insert(tk.END, f"\n{etiqueta} = {val:.6f}")
            self.out.see(tk.END)
            self.out.config(state="disabled")
        except Exception as e:
            messagebox.showerror("Error", str(e))

# -------------------- Run --------------------
if __name__ == "__main__":
    App().mainloop()
