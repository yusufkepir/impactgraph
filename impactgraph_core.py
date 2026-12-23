"""ImpactGraph Pro 0.2 — reproducible low-velocity impact analysis backend.

No displacement or energy channel from a test export is used as an input.
Only measured force versus measured time is used (plus entered impact mass/speed).
Results are *candidates* until the contact window and calibration are reviewed.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import csv, html, math, re, statistics, xml.etree.ElementTree as ET
import numpy as np
from matplotlib.figure import Figure

MASS_DEFAULT = 2.258
GRAVITY = 9.80665
COLORS = ['#0072B2', '#D55E00', '#009E73', '#CC79A7', '#E69F00', '#56B4E9', '#555555']
CHARTS = {
 'Force–time': ('time_ms','force_N','Time (ms)','Force (N)'),
 'Force–displacement': ('displacement_mm','force_N','Displacement (mm)','Force (N)'),
 'Velocity–time': ('time_ms','velocity_m_s','Time (ms)','Velocity (m/s)'),
 'Displacement–time': ('time_ms','displacement_mm','Time (ms)','Displacement (mm)'),
 'Transferred work–time': ('time_ms','work_J','Time (ms)','Transferred work (J)'),
 'Transferred work–displacement': ('displacement_mm','work_J','Displacement (mm)','Transferred work (J)'),
 'Kinetic energy–time': ('time_ms','kinetic_J','Time (ms)','Kinetic energy (J)'),
 'Energy balance–time': ('time_ms','work_J','Time (ms)','Energy (J)'),
}

@dataclass
class Test:
    name: str
    time_ms: np.ndarray
    force_N: np.ndarray
    source: str
    mass_kg: float = MASS_DEFAULT
    energy_J: float = 6.0
    velocity_m_s: float = 0.0
    start_ms: float | None = None
    end_ms: float | None = None
    baseline_N: float = 0.0
    gravity: bool = True
    warnings: list[str] = field(default_factory=list)
    result: dict | None = None
    def __post_init__(self):
        self.velocity_m_s = math.sqrt(2*self.energy_J/self.mass_kg)
        if self.start_ms is None: self.start_ms=float(self.time_ms[0])
        if self.end_ms is None: self.end_ms=float(self.time_ms[-1])


def parse_float(s): return float(str(s).strip().replace(',','.'))

def parameters(pair, a, b):
    a,b=parse_float(a),parse_float(b)
    if not all(math.isfinite(v) and v>0 for v in (a,b)):
        raise ValueError('Both entered kinetic parameters must be positive finite numbers.')
    if pair=='mass_energy': m,e=a,b;v=math.sqrt(2*e/m)
    elif pair=='mass_speed':m,v=a,b;e=.5*m*v*v
    elif pair=='energy_speed':e,v=a,b;m=2*e/v**2
    else:raise ValueError('Unknown parameter pair')
    return m,e,v

def inferred_energy(name, default=6.0):
    match=re.search(r'(\d+(?:[.,]\d+)?)\s*J(?:$|\W)',name,re.I)
    return float(match.group(1).replace(',','.')) if match else default

def from_text(path, max_rows=20000):
    vals=[]
    with open(path,'r',encoding='utf-8-sig',errors='replace') as fh:
        for line in fh:
            seg=re.split(r'[\t; ]+',line.strip())
            if len(seg)<2: seg=line.strip().split(',')
            try:
                if len(seg)>=2:vals.append((parse_float(seg[0]),parse_float(seg[1])))
            except ValueError:continue
    return from_pairs(Path(path).stem, vals, str(path),max_rows)

def from_pairs(name, pairs, source, max_rows=20000):
    z=np.array(pairs,dtype=float)
    if z.ndim!=2 or z.shape[1]!=2 or len(z)<6:raise ValueError(f'{name}: too few numeric Time/Force rows.')
    if len(z)>max_rows:raise ValueError(f'{name}: {len(z):,} data rows exceeds {max_rows:,}.')
    if not np.isfinite(z).all() or np.any(np.diff(z[:,0])<=0):raise ValueError(f'{name}: time must be finite and strictly increasing.')
    test=Test(name,z[:,0],z[:,1],source,energy_J=inferred_energy(name))
    if not re.search(r'\d+(?:[.,]\d+)?\s*J(?:$|\W)',name,re.I):
        test.warnings.append('Nominal impact energy is not given in the file/sheet name; 6 J is a placeholder. Confirm the actual energy before analysis.')
    return test

# Read XLSX from standardized OOXML ZIP without trusting its stored displacement/energy columns.
# For the supplied CEAST workbook each measurement worksheet uses B:time (ms), E:force (N).
_NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_PKG='{http://schemas.openxmlformats.org/package/2006/relationships}'

def from_excel_book(path,max_rows=20000):
    records=[]
    with ZipFile(path) as z:
        wb=ET.fromstring(z.read('xl/workbook.xml'))
        rl=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        ids={x.attrib['Id']:x.attrib['Target'] for x in rl}
        for sh in wb.find(_NS+'sheets'):
            name=sh.attrib['name']
            if name.lower() in ('tabelle1','summary','results'):continue
            rid=sh.attrib.get(_REL+'id')
            if not rid or rid not in ids:continue
            target=ids[rid].lstrip('/')
            if not target.startswith('xl/'):target='xl/'+target
            vals=[]
            with z.open(target) as f:
                for evt,row in ET.iterparse(f,events=['end']):
                    if row.tag!=_NS+'row':continue
                    if int(row.attrib.get('r',0)) <= 1:
                        row.clear(); continue  # Header stores shared-string IDs, not measurements
                    t=force=None
                    for cell in row:
                        if cell.tag!=_NS+'c':continue
                        coordinate=cell.attrib.get('r','')
                        col=re.match(r'[A-Z]+',coordinate)
                        if not col or col.group() not in ('B','E'):continue
                        raw=cell.find(_NS+'v')
                        if raw is None or raw.text is None:continue
                        try:v=float(raw.text)
                        except ValueError:continue
                        if col.group()=='B':t=v
                        else:force=v
                    if t is not None and force is not None:vals.append((t,force))
                    row.clear()
            if vals:records.append(from_pairs(name,vals,str(path),max_rows))
    if not records:raise ValueError('No CEAST test sheets found. Expected Time (ms) in B and Force (N) in E.')
    return records

def smooth_array(x,width=41):
    width=max(3,min(int(width)|1, max(3,len(x)//3)|1))
    if width>len(x):return x.copy()
    return np.convolve(np.pad(x,(width//2,width//2),mode='edge'),np.ones(width)/width,mode='valid')

def suggest_window(test:Test):
    """Find main sustained force pulse, not largest individual sample.
    Head may contain contact, so tail/noise median is only a candidate baseline.
    Onset and separation are ALWAYS reviewable; quality flags used on doubtful records.
    """
    f=test.force_N;t=test.time_ms;n=len(f)
    k=min(300,max(40,n//20))
    head=f[:k];tail=f[-k:]
    mid0=np.median(head);mid1=np.median(tail)
    noise0=1.4826*np.median(np.abs(head-mid0))
    noise1=1.4826*np.median(np.abs(tail-mid1))
    # If contact begins with the file, using head for baseline would erase signal.
    baseline=float(mid1 if noise1<=max(noise0*1.8,10) else mid0)
    sigma=max(5.789, min(noise0,noise1) if min(noise0,noise1)>0 else max(noise0,noise1), 1.)
    dt=np.median(np.diff(t)); width=max(9,min(51,round(0.16/dt)|1))
    smooth=smooth_array(f-baseline,width)
    amp=max(0.,float(np.max(smooth)))
    thresh=max(2.8*sigma,.07*amp,20.)
    active=smooth>thresh
    # Group runs separated by gaps no larger than ~0.6 ms, allowing sensor fluctuation.
    ids=np.flatnonzero(active)
    notes=[]
    if not len(ids):
        test.start_ms=float(t[0]);test.end_ms=float(t[-1]);test.baseline_N=baseline
        test.warnings=['No confident contact pulse was detected; select the window manually.']
        return test.warnings
    gap=max(3,round(.6/dt))
    boundaries=np.where(np.diff(ids)>gap)[0]
    starts=np.r_[0,boundaries+1]; ends=np.r_[boundaries,len(ids)-1]
    segments=[(int(ids[a]),int(ids[b])) for a,b in zip(starts,ends)]
    scores=[float(np.sum(np.maximum(0,smooth[a:b+1]-thresh)))*dt for a,b in segments]
    order=np.argsort(scores)[::-1]
    a,b=segments[order[0]]
    # Go out to a smoothed near-baseline gap on each side; add short context.
    lo=max(0,a-max(2,round(.10/dt))); hi=min(n-1,b+max(2,round(.10/dt)))
    test.start_ms=float(t[lo]); test.end_ms=float(t[hi]); test.baseline_N=baseline
    if lo<3:notes.append('Contact onset may be missing: active pulse touches start of recording.')
    elif t[lo]-t[0] < max(0.2, 20*dt):notes.append('Insufficient pre-impact samples to establish a reliable zero-force baseline.')
    if hi>=n-3:notes.append('Contact end may be missing: active pulse touches end of recording.')
    if abs(float(f[lo]-baseline))>thresh:notes.append('Start is not close to the force baseline.')
    if abs(float(f[hi]-baseline))>thresh:notes.append('End is not close to the force baseline.')
    if len(segments)>1:
        other=[segments[j] for j in order[1:] if scores[j]>.06*scores[order[0]]]
        if other:
            peaks=', '.join(f'{t[(i+j)//2]:.2f} ms' for i,j in other[:4])
            notes.append(f'Additional sustained force event(s) detected near {peaks}; verify which impact to analyze.')
    far=np.argmax(f)
    if far<lo or far>hi:
        notes.append(f'Largest raw single sample ({f[far]:.2f} N at {t[far]:.2f} ms) is OUTSIDE the main contact pulse; possibly a spike/secondary event.')
    # Stability should be checked against true zero-level segments, not only this estimated baseline.
    if abs(mid0-mid1)>max(2.5*sigma,.08*amp):notes.append('Head and tail offsets differ; baseline estimate must be verified.')
    if abs(float(f[0]-baseline))>thresh:notes.append('No reliable pre-impact zero segment detected.')
    if not notes:notes.append('Candidate window found; review before using publication metrics.')
    test.warnings=list(dict.fromkeys(test.warnings+notes))
    return test.warnings

def integrate(test:Test):
    lo=float(test.start_ms); hi=float(test.end_ms)
    s=int(np.searchsorted(test.time_ms,lo));e=int(np.searchsorted(test.time_ms,hi,side='right'))
    if e-s<5:raise ValueError('Select at least 5 data points for the impact.')
    if not math.isfinite(test.mass_kg) or test.mass_kg<=0 or test.velocity_m_s<=0:raise ValueError('Invalid mass or initial speed.')
    tt=(test.time_ms[s:e]-test.time_ms[s])*1e-3
    raw=test.force_N[s:e].copy()
    f=raw-test.baseline_N
    dt=np.diff(tt); impulse=np.r_[0.,np.cumsum(.5*(f[1:]+f[:-1])*dt)]
    g=GRAVITY if test.gravity else 0.0
    v=test.velocity_m_s+g*tt-impulse/test.mass_kg
    x=np.r_[0.,np.cumsum(.5*(v[1:]+v[:-1])*dt)]
    work=np.r_[0.,np.cumsum(.5*(f[1:]+f[:-1])*np.diff(x))]
    KE=.5*test.mass_kg*v**2
    E0=.5*test.mass_kg*test.velocity_m_s**2
    residual=(E0+test.mass_kg*g*x)-(KE+work)
    idxv=np.flatnonzero((v[1:]<=0)&(v[:-1]>0))
    turnover=float(tt[idxv[0]+1]*1e3) if len(idxv) else None
    endpoint_tol=max(12.,.05*max(1,float(np.max(np.abs(f)))))
    # A numerical zero sample inside noisy contact is insufficient to prove separation.
    # Require the short locally averaged start/end to be near the baseline as well.
    edgewidth=min(9,max(3,len(f)//16))
    fc=smooth_array(f,edgewidth)
    closed=(abs(float(fc[0]))<=endpoint_tol and abs(float(fc[-1]))<=endpoint_tol
            and abs(float(f[0]))<=2*endpoint_tol and abs(float(f[-1]))<=2*endpoint_tol)
    rebound=float(KE[-1]) if closed and v[-1]<0 else None
    future=float(KE[-1]) if closed and v[-1]>=0 else None
    status=('Rebound candidate' if rebound is not None else 'Forward-motion candidate' if future is not None else 'End-point unverified; rebound/perforation cannot be determined')
    outcome={
        'time_ms':tt*1e3,'raw_force_N':raw,'force_N':f,'velocity_m_s':v,
        'displacement_mm':x*1000,'work_J':work,'kinetic_J':KE,
        'gravity_work_J':test.mass_kg*g*x,'energy_residual_J':residual,
        'start_ms':float(test.time_ms[s]),'end_ms':float(test.time_ms[e-1]),
        'duration_ms':float(tt[-1]*1000),'peak_force_N':float(np.max(f)),
        'max_abs_displacement_mm':float(np.max(x)*1000),
        'final_displacement_mm':float(x[-1]*1000),
        'initial_energy_J':float(E0),'net_work_J':float(work[-1]),
        'max_work_J':float(np.max(work)),
        'energy_returned_J':float(np.max(work)-work[-1]),
        'final_velocity_m_s':float(v[-1]),'final_kinetic_J':float(KE[-1]),
        'rebound_J':rebound, 'forward_residual_J':future,
        'velocity_reversal_ms':turnover,'status':status,
        'energy_residual_error_J':float(np.max(np.abs(residual))),
        'closed':closed,'endpoint_tol_N':float(endpoint_tol)
    }
    outcome['transferred_fraction_pct']=100*float(work[-1])/E0 if E0 else math.nan
    if not closed: test.warnings.append('Selected endpoints not verified at zero force; energy/rebound figures are provisional.')
    if work[-1]>E0+max(.2,.05*E0)+max(0,test.mass_kg*g*x[-1]):test.warnings.append('Energy transfer exceeds plausible input plus gravity work; review window/units.')
    test.result=outcome
    return outcome

def draw_figure(test:Test,chart_name,comparison=None):
    fig=Figure(figsize=(7.5,4.7),dpi=110,facecolor='white',layout='constrained')
    ax=fig.subplots()
    ax.spines[['top','right']].set_visible(False)
    ax.grid(color='#DFE5EA',linewidth=.6,alpha=.65)
    if chart_name=='Full signal / selection':
        ax.plot(test.time_ms,test.force_N,color='#8A94A4',linewidth=.7,label='Measured force')
        ax.axvspan(test.start_ms,test.end_ms,color='#0072B2',alpha=.12,label='Candidate impact range')
        ax.axhline(test.baseline_N,color='#D55E00',ls='--',lw=1,label='Candidate baseline')
        ax.set(xlabel='Time (ms)',ylabel='Raw force (N)')
        ax.legend(fontsize=8,frameon=False)
    else:
        xs,ys,xlabel,ylabel=CHARTS[chart_name]
        tests=comparison if comparison else [test]
        for i,t in enumerate(tests):
            if t.result is None:integrate(t)
            d=t.result
            yy=d[ys].copy() if ys=='force_N' else d[ys]
            if ys=='force_N' and d.get('closed'):
                # VISUAL only. Numerical integration always uses the measured, corrected F.
                yy[0]=0.0;yy[-1]=0.0
            if chart_name=='Energy balance–time':
                ax.plot(d[xs],d['work_J'],label=f'{t.name} · Transferred',color=COLORS[i%len(COLORS)],lw=1.5)
                ax.plot(d[xs],d['kinetic_J'],label=f'{t.name} · Kinetic',color=COLORS[i%len(COLORS)],ls='--',lw=1.3)
                ax.plot(d[xs],d['gravity_work_J']+d['initial_energy_J'],label=f'{t.name} · Input + gravity',color=COLORS[i%len(COLORS)],ls=':',lw=1.25)
            else:
                ax.plot(d[xs],yy,label=t.name,color=COLORS[i%len(COLORS)],lw=1.45)
        ax.set(xlabel=xlabel,ylabel=ylabel)
        if len(tests)>1 or chart_name=='Energy balance–time':ax.legend(fontsize=8,frameon=False,ncol=2)
        if chart_name not in ('Force–displacement','Transferred work–displacement') and all(t.result['time_ms'][0]==0 for t in tests):ax.set_xlim(left=0)
        if chart_name.startswith('Force–'):
            ax.axhline(0,color='#444444',lw=.75)
    ax.set_title(chart_name,fontweight='semibold',fontsize=13,pad=12)
    ax.tick_params(labelsize=9)
    ax.xaxis.label.set_fontsize(10);ax.yaxis.label.set_fontsize(10)
    return fig

def chart_data(test,chart_name):
    r=test.result or integrate(test)
    if chart_name=='Full signal / selection':return test.time_ms,test.force_N,'Time (ms)','Raw force (N)'
    x,y,xl,yl=CHARTS[chart_name]
    display_y=r[y].copy() if y=='force_N' else r[y]
    if y=='force_N' and r.get('closed'):
        display_y[0]=0.0; display_y[-1]=0.0  # Chart only; processed dataset unchanged.
    return r[x],display_y,xl,yl

def labtalk_file(test,chart_name,csv_filename):
    x,y,xl,yl=chart_data(test,chart_name)
    # OriginLab labtalk plotxy(1,2) ID 200 is line chart per Origin docs.
    return f'''// ImpactGraph Pro | {test.name} | {chart_name}
// Keep this .ogs beside {csv_filename}; open in Origin's Script Window.
newbook;
string pth$ = system.path.program$; // replace with folder of exported CSV if needed
// IMPORTANT: Set the CSV's absolute path below on your PC:
string source$ = "{csv_filename}";
impASC fname:=source$;
plotxy iy:=(1,2) plot:=200;
set %C -cl color("#0072B2");
set %C -w 750; // 1.5 pt (500 units = 1 pt)
label -xb ({xl});
label -yl ({yl});
layer.x.from = {max(0,float(np.min(x))) if 'Time' in xl else float(np.min(x)):.12g};
// Set axis titles in Origin via Format -> Axes if your template differs.
// X: {xl} | Y: {yl}
// Color: #0072B2 | 1.45 pt | Arial | white background
'''

# Portable XLSX output via the standard OOXML ZIP format, with editable measured/calculated
# numerical data and a high-resolution figure embedded in the first worksheet.
def export_xlsx(path,test,chart_name,figure):
    import datetime
    t=test.result or integrate(test)
    x,y,xlabel,ylabel=chart_data(test,chart_name)
    pic=BytesIO();figure.savefig(pic,format='png',dpi=250,facecolor='white');png=pic.getvalue()
    esc=lambda v:html.escape(str(v),quote=False)
    sheets=[]
    # Figure header + preview is on first worksheet, processed series on second.
    sheets.append([['ImpactGraph Pro · '+test.name],['Graph: '+chart_name],['X: '+xlabel],['Y: '+ylabel],['Figure is embedded below; numerical XY data are editable in XY Data.']])
    sheets.append([[xlabel,ylabel]] + [[float(i),float(j)] for i,j in zip(x,y)])
    arrays=['time_ms','raw_force_N','force_N','velocity_m_s','displacement_mm','work_J','kinetic_J','gravity_work_J']
    sheets.append([[a for a in arrays]]+[[float(t[a][i]) for a in arrays] for i in range(len(t['time_ms']))])
    info=['initial_energy_J','peak_force_N','max_abs_displacement_mm','final_displacement_mm','duration_ms','net_work_J','max_work_J','energy_returned_J','final_velocity_m_s','final_kinetic_J','rebound_J','forward_residual_J','transferred_fraction_pct','status','closed','energy_residual_error_J']
    sheets.append([['Metric','Result']]+[[k,t[k] if t[k] is not None else 'Not determined'] for k in info]+[['Warning',w] for w in test.warnings])
    sheets.append([['Property','Value'],['Experiment',test.name],['Source',test.source],['Mass (kg)',test.mass_kg],['Entered impact energy (J)',test.energy_J],['Impact speed (m/s)',test.velocity_m_s],['Contact start in source (ms)',test.start_ms],['Contact end in source (ms)',test.end_ms],['Baseline correction (N)',test.baseline_N],['Gravity included',str(test.gravity)],['Processing', 'Trapezoidal integration of force impulse; calculated velocity/displacement/work; measured displacement ignored'],['Created',datetime.datetime.now().isoformat(timespec='minutes')]])
    names=['Figure','XY Data','Processed Data','Summary','Parameters']
    def colname(i):
        out='';i+=1
        while i: i,r=divmod(i-1,26);out=chr(65+r)+out
        return out
    def cellxml(i,j,v):
        a=f'{colname(j)}{i}'
        if isinstance(v,(int,float,np.integer,np.floating)) and math.isfinite(float(v)):
            return f'<c r="{a}"><v>{float(v):.14g}</v></c>'
        return f'<c r="{a}" t="inlineStr"><is><t>{esc(v)}</t></is></c>'
    with ZipFile(path,'w',ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'''+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,6))+'''<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>''')
        z.writestr('_rels/.rels','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''')
        z.writestr('xl/workbook.xml','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'''+''.join(f'<sheet name="{esc(n)}" sheetId="{i}" r:id="rId{i}"/>' for i,n in enumerate(names,1))+'''</sheets></workbook>''')
        z.writestr('xl/_rels/workbook.xml.rels','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'''+''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,6))+'''</Relationships>''')
        for index,rows in enumerate(sheets,1):
            worksheet='''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheetViews><sheetView workbookViewId="0"/></sheetViews><cols><col min="1" max="1" width="31" customWidth="1"/><col min="2" max="12" width="20" customWidth="1"/></cols><sheetData>'''
            worksheet+=''.join(f'<row r="{i}">'+''.join(cellxml(i,j,v) for j,v in enumerate(row))+'</row>' for i,row in enumerate(rows,1))+'</sheetData>'
            if index==1:worksheet+='<drawing r:id="rId1"/>'
            worksheet+='</worksheet>'
            z.writestr(f'xl/worksheets/sheet{index}.xml',worksheet)
        z.writestr('xl/worksheets/_rels/sheet1.xml.rels','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/></Relationships>''')
        z.writestr('xl/drawings/drawing1.xml','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><xdr:oneCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>7</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:ext cx="7620000" cy="4800000"/><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="1" name="Publication figure"/><xdr:cNvPicPr/></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor></xdr:wsDr>''')
        z.writestr('xl/drawings/_rels/drawing1.xml.rels','''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"/></Relationships>''')
        z.writestr('xl/media/image1.png',png)
