"""ImpactGraph Pro 0.2 — Windows GUI. Run with Python 3.10+ and numpy/matplotlib."""
import csv, os, re, sys, threading, zipfile, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from impactgraph_core import (Test, parameters, from_text, from_excel_book, suggest_window,
    integrate, draw_figure, chart_data, labtalk_file, export_xlsx, CHARTS)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('ImpactGraph Pro 0.2 | Scientific impact analysis')
        self.geometry('1460x880');self.minsize(1080,700)
        self.tests={};self.selected=None;self.figure=None;self.comparison=None
        self.pair=tk.StringVar(value='mass_energy')
        self.mass=tk.StringVar(value='2.258');self.energy=tk.StringVar(value='6');self.speed=tk.StringVar(value='2.305112')
        self.a=tk.StringVar(value='0.0');self.b=tk.StringVar(value='10.0');self.base=tk.StringVar(value='0.0')
        self.gravity=tk.BooleanVar(value=True)
        self.chart=tk.StringVar(value='Force–time');self.status=tk.StringVar(value='Load a CEAST TXT/CSV or the original multi-sheet Excel workbook.')
        self._layout();self._update_pair()

    def _layout(self):
        self.configure(bg='#F4F7FA')
        sty=ttk.Style(self)
        if 'clam' in sty.theme_names():sty.theme_use('clam')
        sty.configure('TButton',padding=(10,6));sty.configure('Treeview',rowheight=25,font=('Segoe UI',9))
        sty.configure('Treeview.Heading',font=('Segoe UI',9,'bold'))
        head=ttk.Frame(self,padding=(14,10));head.pack(fill='x')
        ttk.Label(head,text='ImpactGraph Pro',font=('Segoe UI',20,'bold')).pack(side='left')
        ttk.Label(head,text='0.2 · Force in N · raw data preserved',foreground='#526479').pack(side='left',padx=12)
        ttk.Button(head,text='Open TXT / CSV',command=self.open_text).pack(side='right',padx=3)
        ttk.Button(head,text='Open multi-sheet Excel',command=self.open_excel).pack(side='right',padx=3)
        kinetic=ttk.LabelFrame(self,text='1  |  Impact kinetic parameters — enter any two',padding=8)
        kinetic.pack(fill='x',padx=12,pady=(0,4))
        radios=ttk.Frame(kinetic);radios.pack(fill='x')
        for title,key in [('Mass + Energy','mass_energy'),('Mass + Velocity','mass_speed'),('Energy + Velocity','energy_speed')]:
            ttk.Radiobutton(radios,text=title,variable=self.pair,value=key,command=self._update_pair).pack(side='left',padx=(0,25))
        entries=ttk.Frame(kinetic);entries.pack(fill='x',pady=(7,0))
        self.inputs=[]
        for title,var in [('Mass (kg)',self.mass),('Impact energy (J)',self.energy),('Impact velocity (m/s)',self.speed)]:
            segment=ttk.Frame(entries);segment.pack(side='left',padx=(0,15))
            ttk.Label(segment,text=title).pack(anchor='w')
            e=ttk.Entry(segment,textvariable=var,width=18);e.pack(anchor='w');self.inputs.append(e)
        ttk.Button(entries,text='Apply to selected test',command=self.apply).pack(side='left',padx=7,anchor='s')
        ttk.Checkbutton(entries,text='Include gravity (g = 9.80665 m/s²)',variable=self.gravity,command=self.reanalyse).pack(side='left',padx=8,anchor='s')
        main=ttk.PanedWindow(self,orient='horizontal');main.pack(fill='both',expand=True,padx=12,pady=(3,4))
        left=ttk.Frame(main,width=302);right=ttk.Frame(main)
        main.add(left,weight=1);main.add(right,weight=4)
        ttk.Label(left,text='Experiments',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(3,6))
        self.tree=ttk.Treeview(left,columns=('E','rows','state'),show='tree headings',selectmode='extended',height=12)
        self.tree.heading('#0',text='Sample');self.tree.heading('E',text='J');self.tree.heading('rows',text='Rows');self.tree.heading('state',text='Contact')
        self.tree.column('#0',width=133,stretch=True);self.tree.column('E',width=39,anchor='center');self.tree.column('rows',width=60,anchor='e');self.tree.column('state',width=74,anchor='center')
        scr=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=scr.set)
        self.tree.pack(fill='both',expand=True,side='left');scr.pack(side='right',fill='y')
        # Additional tools go below tree in side toolbar.
        toolbar=ttk.Frame(right);toolbar.pack(fill='x')
        ttk.Label(toolbar,text='2  |  Contact window (source time, ms)',font=('Segoe UI',10,'bold')).pack(side='left',padx=(0,14))
        for label,var in [('Start',self.a),('End',self.b),('Baseline N',self.base)]:
            ttk.Label(toolbar,text=label).pack(side='left',padx=(6,3))
            ttk.Entry(toolbar,textvariable=var,width=9).pack(side='left')
        ttk.Button(toolbar,text='Auto detect',command=self.detect).pack(side='left',padx=5)
        ttk.Button(toolbar,text='Analyze / confirm',command=self.analyze).pack(side='left',padx=5)
        chartbar=ttk.Frame(right,padding=(0,10,0,6));chartbar.pack(fill='x')
        ttk.Label(chartbar,text='3  |  Graph',font=('Segoe UI',10,'bold')).pack(side='left',padx=(0,10))
        cb=ttk.Combobox(chartbar,textvariable=self.chart,values=['Full signal / selection']+list(CHARTS),width=31,state='readonly')
        cb.pack(side='left',padx=(0,9));cb.bind('<<ComboboxSelected>>',lambda _:self.plot())
        ttk.Button(chartbar,text='Compare selected tests',command=self.compare).pack(side='left')
        ttk.Button(chartbar,text='Single graph',command=self.single).pack(side='left',padx=5)
        area=ttk.Frame(right);area.pack(fill='both',expand=True)
        self.placeholder=ttk.Label(area,text='Load a test, inspect the detected impact range, then analyze.',foreground='#667483')
        self.placeholder.pack(expand=True)
        self.figarea=area
        metrics=ttk.LabelFrame(right,text='Calculated results (recomputed from measured force; device displacement ignored)',padding=8)
        metrics.pack(fill='x',pady=(5,3))
        self.metric=tk.Text(metrics,height=5,wrap='word',borderwidth=0,background='#F6F8FA',font=('Consolas',9),state='disabled')
        self.metric.pack(fill='x')
        exports=ttk.LabelFrame(right,text='4  |  Download the currently displayed graph and its data',padding=8)
        exports.pack(fill='x',pady=(3,0))
        for name,key in [('PNG 600 dpi','png'),('SVG','svg'),('PDF','pdf'),('Origin script + CSV','origin'),('Excel + graph','xlsx'),('All graphs (ZIP)','zip')]:
            ttk.Button(exports,text=name,command=lambda typ=key:self.export(typ)).pack(side='left',padx=3)
        note=ttk.Frame(self,padding=(14,3));note.pack(fill='x')
        ttk.Label(note,textvariable=self.status,foreground='#985A16',wraplength=1400).pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>',self.choose)

    def _update_pair(self):
        for e in self.inputs:e.configure(state='normal')
        try:
            key=self.pair.get()
            if key=='mass_energy':m,e,v=parameters(key,self.mass.get(),self.energy.get())
            elif key=='mass_speed':m,e,v=parameters(key,self.mass.get(),self.speed.get())
            else:m,e,v=parameters(key,self.energy.get(),self.speed.get())
            for var,val in zip((self.mass,self.energy,self.speed),(m,e,v)):var.set(f'{val:.9g}')
        except (ValueError,ZeroDivisionError):pass
        self.inputs[{'mass_energy':2,'mass_speed':1,'energy_speed':0}[self.pair.get()]].configure(state='disabled')

    def _current(self):
        if self.selected is None:raise ValueError('Choose an experiment in the left table.')
        return self.tests[self.selected]

    def add_test(self,t):
        name=t.name
        if name in self.tests:
            i=2
            while f'{name} ({i})' in self.tests:i+=1
            name=f'{name} ({i})';t.name=name
        self.tests[name]=t
        self.tree.insert('', 'end',iid=name,text=name,values=(f'{t.energy_J:g}',len(t.time_ms),'Loaded'))

    def open_text(self):
        paths=filedialog.askopenfilenames(title='Select CEAST time / force exports',filetypes=[('Text / CSV','*.txt *.csv *.dat'),('All','*.*')])
        for p in paths:
            try:self.add_test(from_text(p))
            except Exception as exc:messagebox.showerror('Import error',f'{Path(p).name}: {exc}')
        if paths:
            self.status.set(f'Imported {len(paths)} file(s). Data are in Newton; no sensor calibration multiplier applied.')
            self.tree.selection_set(self.tree.get_children('')[-1]);self.tree.see(self.tree.get_children('')[-1])

    def open_excel(self):
        p=filedialog.askopenfilename(title='Open multi-sheet CEAST Excel export',filetypes=[('Excel workbook','*.xlsx')])
        if not p:return
        self.status.set('Reading test sheets; this may take a few seconds...');self.update_idletasks()
        def run():
            try:
                tests=from_excel_book(p)
                self.after(0,lambda:self._finish_excel(tests))
            except Exception as err:
                reason=str(err)
                self.after(0,lambda:messagebox.showerror('Workbook import error',reason))
        threading.Thread(target=run,daemon=True).start()

    def _finish_excel(self,tests):
        for t in tests:self.add_test(t)
        self.status.set(f'Imported {len(tests)} experiments. Time = column B (ms), force = column E (N). Excel displacement/energy columns were ignored.')
        if tests:self.tree.selection_set(self.tree.get_children('')[0])

    def choose(self,_=None):
        ids=self.tree.selection()
        if not ids:return
        self.selected=ids[0];self.comparison=None
        t=self.tests[self.selected]
        self.mass.set(f'{t.mass_kg:.9g}');self.energy.set(f'{t.energy_J:.9g}');self.speed.set(f'{t.velocity_m_s:.9g}')
        self._update_pair();self.gravity.set(t.gravity)
        self.a.set(f'{t.start_ms:.8g}');self.b.set(f'{t.end_ms:.8g}');self.base.set(f'{t.baseline_N:.7g}')
        self.plot()

    def apply(self):
        try:
            self._update_pair();key=self.pair.get()
            if key=='mass_energy':m,e,v=parameters(key,self.mass.get(),self.energy.get())
            elif key=='mass_speed':m,e,v=parameters(key,self.mass.get(),self.speed.get())
            else:m,e,v=parameters(key,self.energy.get(),self.speed.get())
            t=self._current();t.mass_kg=m;t.energy_J=e;t.velocity_m_s=v;t.gravity=self.gravity.get();t.result=None
            self.status.set(f'Applied parameters to {t.name}: {m:.5g} kg, {e:.5g} J, {v:.5g} m/s.')
            self.plot()
        except Exception as exc:messagebox.showerror('Parameter error',str(exc))

    def reanalyse(self):
        if self.selected:
            t=self._current();t.gravity=self.gravity.get();t.result=None;self.plot()

    def detect(self):
        try:
            t=self._current();warnings=suggest_window(t)
            self.a.set(f'{t.start_ms:.8g}');self.b.set(f'{t.end_ms:.8g}');self.base.set(f'{t.baseline_N:.8g}')
            self.tree.set(t.name,'state','Review');self.chart.set('Full signal / selection')
            self.status.set(' | '.join(warnings));self.plot()
        except Exception as exc:messagebox.showerror('Detection error',str(exc))

    def analyze(self):
        try:
            t=self._current();t.start_ms=float(self.a.get().replace(',','.'));t.end_ms=float(self.b.get().replace(',','.'))
            t.baseline_N=float(self.base.get().replace(',','.'));t.gravity=self.gravity.get()
            if t.start_ms>=t.end_ms:raise ValueError('Start must be earlier than end.')
            t.warnings=[] # refresh on each review: do not accumulate stale warnings
            r=integrate(t)
            self.tree.set(t.name,'state','Review' if not r['closed'] else 'Analyzed')
            self.status.set(f'{t.name}: {r["status"]}. Endpoint/offset review is essential before publication.')
            self.chart.set('Force–time');self.comparison=None;self.plot()
        except Exception as exc:messagebox.showerror('Analysis error',str(exc))

    def _ready(self,t):
        if t.result is None:
            suggest_window(t);integrate(t)
            if self.selected==t.name:
                self.a.set(f'{t.start_ms:.8g}');self.b.set(f'{t.end_ms:.8g}');self.base.set(f'{t.baseline_N:.8g}')
            self.tree.set(t.name,'state','Review')
        return t.result

    def compare(self):
        ids=self.tree.selection()
        if len(ids)<2:return messagebox.showinfo('Comparison','Select two or more tests using Ctrl/Shift, then click Compare.')
        if self.chart.get()=='Full signal / selection':self.chart.set('Force–time')
        try:
            selected=[self.tests[i] for i in ids]
            for t in selected:self._ready(t)
            self.selected=ids[0];self.comparison=selected;self.plot()
            self.status.set(f'Comparison of {len(selected)} tests. Per-test impact windows remain independently editable.')
        except Exception as exc:messagebox.showerror('Comparison error',str(exc))

    def single(self):self.comparison=None;self.plot()

    def plot(self):
        if self.selected is None:return
        t=self._current();kind=self.chart.get()
        try:
            if kind!='Full signal / selection':self._ready(t)
            fig=draw_figure(t,kind,self.comparison if kind!='Full signal / selection' else None)
            self.figure=fig
            if self.placeholder is not None:
                self.placeholder.destroy();self.placeholder=None
            if getattr(self,'canvas',None):
                self.canvas.get_tk_widget().destroy()
                if getattr(self,'nav',None):self.nav.destroy()
            self.canvas=FigureCanvasTkAgg(fig,master=self.figarea)
            self.canvas.get_tk_widget().pack(fill='both',expand=True)
            self.nav=NavigationToolbar2Tk(self.canvas,self.figarea,pack_toolbar=False);self.nav.update();self.nav.pack(fill='x')
            self.canvas.draw_idle()
            self._metrics(t)
        except Exception as exc:self.status.set(f'Plot issue: {exc}')

    def _metrics(self,t):
        r=t.result
        if r is None:content='Select Auto detect; verify the contact window; then Analyze / confirm.'
        else:
            def v(a,fmt='.4f'):return 'not established' if a is None else format(a,fmt)
            content=(f"Peak force: {v(r['peak_force_N'],'.2f')} N  |  Duration: {v(r['duration_ms'],'.2f')} ms  |  "
              f"Maximum displacement: {v(r['max_abs_displacement_mm'],'.3f')} mm\n"
              f"Impact energy: {v(r['initial_energy_J'])} J  |  Net transferred work: {v(r['net_work_J'])} J "
              f"({v(r['transferred_fraction_pct'],'.1f')}%)  |  Maximum transferred work: {v(r['max_work_J'])} J\n"
              f"Final velocity: {v(r['final_velocity_m_s'])} m/s  |  Final kinetic: {v(r['final_kinetic_J'])} J  |  "
              f"Rebound: {v(r['rebound_J'])} J  |  Remaining forward energy: {v(r['forward_residual_J'])} J\n"
              f"Decision: {r['status']}. Check actual specimen damage to distinguish penetration from rebound.\n"
              + ('WARNINGS: '+'; '.join(t.warnings[:3]) if t.warnings else 'Contact window selected; verify with test report.'))
        self.metric.configure(state='normal');self.metric.delete('1.0','end');self.metric.insert('1.0',content);self.metric.configure(state='disabled')

    def _save_figure(self,out,ext,fig=None):
        fig=fig or self.figure
        fig.savefig(out,format=ext,dpi=600 if ext=='png' else 140,facecolor='white')

    def _write_xy_csv(self,pathname,test,kind):
        x,y,xl,yl=chart_data(test,kind)
        with open(pathname,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow([xl,yl]);w.writerows(zip(x,y))

    def export(self,typ):
        try:
            t=self._current();self._ready(t)
            kind=self.chart.get()
            if self.comparison and typ in ('xlsx','origin'):
                return messagebox.showwarning('Selection','Excel and Origin downloads currently export a single experiment. Click Single graph first.')
            if self.comparison and typ=='zip':
                return messagebox.showwarning('Selection','All graphs ZIP is available for one experiment. Click Single graph first.')
            clean=re.sub(r'[^A-Za-z0-9_\-]+','_',kind).strip('_')
            name=re.sub(r'[^A-Za-z0-9_\-]+','_',t.name).strip('_')
            stem=f'{name}_{clean}'
            if typ in ('png','svg','pdf'):
                p=filedialog.asksaveasfilename(initialfile=stem+'.'+typ,defaultextension='.'+typ,filetypes=[(typ.upper(),'*.'+typ)])
                if p:self._save_figure(p,typ);self.status.set(f'Saved figure: {p}')
            elif typ in ('xlsx','origin'):
                ext='.xlsx' if typ=='xlsx' else '.ogs'
                p=filedialog.asksaveasfilename(initialfile=stem+ext,defaultextension=ext,filetypes=[(ext,'*'+ext)])
                if not p:return
                if typ=='xlsx':
                    export_xlsx(p,t,kind,self.figure)
                else:
                    csvpath=str(Path(p).with_suffix('.csv'))
                    self._write_xy_csv(csvpath,t,kind)
                    script=labtalk_file(t,kind,csvpath.replace('\\','/'))
                    Path(p).write_text(script,encoding='utf-8-sig')
                self.status.set(f'Saved {ext} export: {p}')
            elif typ=='zip':
                p=filedialog.asksaveasfilename(initialfile=name+'_publication_graphs.zip',defaultextension='.zip',filetypes=[('ZIP','*.zip')])
                if not p:return
                self.status.set('Generating publication package; please wait...');self.update_idletasks()
                with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
                    for graph in CHARTS:
                        fig=draw_figure(t,graph)
                        graphstem=re.sub(r'[^A-Za-z0-9_\-]+','_',graph).strip('_')
                        for ext in ('png','svg','pdf'):
                            from io import BytesIO
                            stream=BytesIO();fig.savefig(stream,format=ext,dpi=600 if ext=='png' else 140,facecolor='white')
                            z.writestr(f'{name}/{graphstem}.{ext}',stream.getvalue())
                        from io import StringIO
                        x,y,xlabel,ylabel=chart_data(t,graph)
                        sio=StringIO();w=csv.writer(sio);w.writerow([xlabel,ylabel]);w.writerows(zip(x,y))
                        z.writestr(f'{name}/{graphstem}.csv',sio.getvalue())
                        z.writestr(f'{name}/{graphstem}.ogs',labtalk_file(t,graph,f'{graphstem}.csv'))
                    fig=draw_figure(t,'Force–time')
                    from tempfile import TemporaryDirectory
                    with TemporaryDirectory() as temp:
                        xls=Path(temp)/'Figure_and_results.xlsx'
                        export_xlsx(xls,t,'Force–time',fig)
                        z.write(xls,f'{name}/Figure_and_results.xlsx')
                    z.writestr(f'{name}/READ_ME_FIRST.txt',
                          'Calculated using original force [N] and time [ms] only.\n'
                          'Review automatically detected impact window and baseline before citing results.\n'
                          'Transferred work is NOT proof of irreversible energy absorption.\n'
                          'A forward-going striker is NOT automatically proof of specimen perforation.\n')
                self.status.set(f'Exported all graphs and data: {p}')
            else:raise ValueError('Unknown export type')
        except Exception as exc:messagebox.showerror('Export error',str(exc))

if __name__=='__main__':App().mainloop()
