"""Render publication figures from original candidate-level histories (no simulations).

Usage:
  python render_candidate_level_figures.py INPUT_ROOT OUTPUT_ROOT
INPUT_ROOT = calibration/raw_behaviorsearch (Test1–Test4 folders), or original
historical calibration folder containing Calibration_20260203_Test1 etc.
Outputs preserve the manuscript and repository filenames.
Requirements: Python 3, numpy, pandas, scipy, matplotlib.
The accompanying R scripts implement the same diagnostics; these Python figures
were rendered and numerically checked independently of R.
"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, ScalarFormatter
from matplotlib.lines import Line2D
import shutil

PARAMS = {
    "a": "Resistance lower bound (a)",
    "b_minus_a": "Nominal rescaling width",
    "r_weight_growth": "Growth resistance weight",
    "r_weight_estab": "Establishment resistance weight",
    "kernel_decay": "Dispersal kernel decay (1/m)",
    "dispersal_radius_m": "Maximum dispersal distance (m)",
    "maturity_age_years": "Minimum reproductive age (years)",
    "min_sup_for_reproduction": "Minimum reproductive surface (m²)",
    "gamma_recovery": "Post-management recovery time (years)",
    "management_reset_size": "Post-management reset surface (m²)",
}
KEYS=list(PARAMS)
GROUPS=[("Biotic resistance",KEYS[:4]),("Dispersal kernel",KEYS[4:6]),
        ("Reproduction thresholds",KEYS[6:8]),("Reset and recovery",KEYS[8:])]
HIST=["Calibration_20260203_Test1","Calibration_20260204_Test2",
      "Calibration_20260206_Test3A","Calibration_20260208_Test3B"]
# Preserve the R sensitivity table's parameter ordering.
TABLE_ORDER=["r_weight_growth","r_weight_estab","gamma_recovery","maturity_age_years",
             "min_sup_for_reproduction","dispersal_radius_m","kernel_decay",
             "management_reset_size","a","b_minus_a"]
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,
                     "axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelsize":10,"axes.titlesize":10,
                     "xtick.labelsize":9,"ytick.labelsize":9,
                     "pdf.fonttype":42,"savefig.facecolor":"white"})

def load(root):
    data={}
    for i, hist in enumerate(HIST,1):
        p=root/f"Test{i}"/"MySearchOutput.objectiveFunctionHistory.csv"
        if not p.exists(): p=root/hist/p.name
        # Round-trip decimal parsing is essential to preserve exact ties.
        d=pd.read_csv(p,float_precision="round_trip")
        assert len(d)==800 and d["search-number"].value_counts().eq(160).all() and d["search-number"].nunique()==5
        assert d["num-replicates"].eq(7).all()
        d=d.rename(columns={c:c[:-1].replace("-","_") for c in d if c.endswith("*")})
        assert "kernel_decay" in d
        assert len([p for p in KEYS if p in d]) == [8,8,8,10][i-1]
        assert np.isfinite(d[["fitness"]+[p for p in KEYS if p in d]]).all().all()
        data[i]=d
    return data

def diagnostics(data):
    rows=[]
    for i,d in data.items():
        for p in TABLE_ORDER:
            if p in d:
                rho,pval=spearmanr(d[p],d.fitness);n=len(d)
            else: rho,pval,n=np.nan,np.nan,0
            rows.append(dict(test=f"Test {i}",parameter=p,rho=rho,p_value=pval,
                             n_pairs=n,abs_rho=abs(rho),parameter_label=PARAMS[p]))
    return pd.DataFrame(rows)

def save(fig, path):
    for ext in ("png","pdf"):
        fig.savefig(Path(str(path)+"."+ext),dpi=300)
    plt.close(fig)

def grid(ax,axis="x"):
    ax.set_axisbelow(True)
    ax.grid(axis=axis,color="#dddddd",linewidth=.65)

def ranges(d, dest):
    near=d.sort_values("fitness",kind="stable").head(40)
    fig=plt.figure(figsize=(8.3,9))
    gs=fig.add_gridspec(9,2,height_ratios=[.28,1,1,.28,1,.28,1,.28,1],
                        hspace=.92,wspace=.30,left=.095,right=.96,top=.96,bottom=.075)
    row=0
    for g,params in GROUPS:
        head=fig.add_subplot(gs[row,:]);head.axis("off");head.text(0,.40,g,fontweight="bold",fontsize=12,ha="left",va="center")
        row+=1
        for j,p in enumerate(params):
            ax=fig.add_subplot(gs[row+j//2,j%2]);lo,med,hi=np.quantile(near[p],[.05,.5,.95],method="linear")
            spread=max(hi-lo,abs(med)*.05,1e-8)
            ax.errorbar(med,0,xerr=[[med-lo],[hi-med]],fmt="o",color="black",markersize=5,capsize=4,lw=1.5)
            ax.set_xlim(max(0,lo-.12*spread),hi+.12*spread);ax.set_ylim(-.5,.5);ax.set_yticks([])
            ax.spines["left"].set_visible(False);ax.set_title(PARAMS[p],loc="left",pad=4)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=4));ax.xaxis.set_major_formatter(ScalarFormatter(useOffset=False));grid(ax)
        row+=(len(params)+1)//2
    fig.text(.095,.023,"Points: medians; bars: 5th–95th percentiles (n = 40). Each parameter has its own numerical scale.",fontsize=8.5)
    save(fig,dest)

def lollipop(ax, d, order, xlim=.75):
    r=d.set_index("parameter").loc[order]
    y=np.arange(len(r));rho=r.rho.to_numpy()
    ax.hlines(y,0,np.abs(rho),color="#333333",linewidth=1.2)
    ax.scatter(np.abs(rho[rho<0]),y[rho<0],facecolors="white",edgecolors="black",s=40,zorder=3,clip_on=False)
    ax.scatter(np.abs(rho[rho>=0]),y[rho>=0],color="black",s=40,zorder=3,clip_on=False)
    ax.set_yticks(y,[PARAMS[p] for p in order]);ax.set_ylim(len(r)-.55,-.55);ax.set_xlim(0,xlim)
    ax.set_xticks(np.arange(0,.61,.2));ax.tick_params(axis="y",length=0);grid(ax)

def legend(fig,y=.025):
    handles=[Line2D([],[],marker="o",ls="none",mfc="white",mec="black",label="Negative"),
             Line2D([],[],marker="o",ls="none",mfc="black",mec="black",label="Positive")]
    fig.legend(handles=handles,ncol=2,title="Sign of ρ",loc="lower center",bbox_to_anchor=(.5,y),frameon=False)

def fig5(tab,dest):
    d=tab[tab.test=="Test 4"]
    fig,axes=plt.subplots(4,1,figsize=(9,6.7),sharex=True,
                         gridspec_kw={"height_ratios":[4,2,2,2],"hspace":.57})
    fig.subplots_adjust(left=.46,right=.96,top=.95,bottom=.17)
    for i,(ax,(g,params)) in enumerate(zip(axes,GROUPS)):
        lollipop(ax,d,params);ax.set_title(g,loc="left",fontweight="bold",fontsize=11,pad=3)
        if i<3: ax.tick_params(axis="x",bottom=False,labelbottom=False)
    axes[-1].set_xlabel("Absolute Spearman rank correlation (|ρ|) with calibration error")
    legend(fig,.01);save(fig,dest)

def b4(tab,dest):
    fig,axes=plt.subplots(2,2,figsize=(14,9))
    fig.subplots_adjust(left=.24,right=.98,bottom=.13,top=.94,wspace=.95,hspace=.32)
    for i,ax in enumerate(axes.flat,1):
        d=tab[(tab.test==f"Test {i}")&tab.rho.notna()].sort_values("abs_rho",ascending=False)
        lollipop(ax,d,list(d.parameter));ax.set_title(f"Test {i}",fontweight="bold",loc="left",fontsize=12)
    fig.supxlabel("Absolute Spearman rank correlation (|ρ|) with calibration error",y=.073)
    legend(fig,.005);save(fig,dest)

def local_quadratic(x,y,span=.75,n_eval=80):
    """Direct local quadratic least squares with tricube weights (LOESS).
    Non-robust Gaussian family, matching R's degree=2/span=.75 specification.
    R and this implementation can differ slightly at ties and boundaries.
    """
    x=np.asarray(x,float);y=np.asarray(y,float)
    xp=np.linspace(x.min(),x.max(),n_eval)
    radius_idx=max(2,int(np.floor(span*len(x)))-1)
    ans=[]
    for z in xp:
        dist=np.abs(x-z);radius=np.partition(dist,radius_idx)[radius_idx]
        if radius<=0: radius=np.min(dist[dist>0]) if np.any(dist>0) else 1
        u=(x-z)/radius;weights=(1-np.minimum(np.abs(u),1)**3)**3
        X=np.column_stack([np.ones(len(x)),u,u*u]);sw=np.sqrt(weights)
        ans.append(np.linalg.lstsq(X*sw[:,None],y*sw,rcond=None)[0][0])
    return xp,np.array(ans)

def scatter(d,i):
    use=[p for p in KEYS if p in d]
    fig,axes=plt.subplots((len(use)+2)//3,3,figsize=(11,10 if len(use)>9 else 8.5))
    fig.subplots_adjust(left=.08,right=.985,top=.94,bottom=.08,wspace=.32,hspace=.58)
    for ax,p in zip(axes.flat,use):
        ax.scatter(d[p],d.fitness,s=6,alpha=.25,color="#333333",linewidths=0,rasterized=True)
        x,y=local_quadratic(d[p],d.fitness);ax.plot(x,y,color="#1f5a88",lw=1.7)
        ax.set_title(PARAMS[p],fontsize=9.5,pad=5)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4));ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.xaxis.set_major_formatter(ScalarFormatter(useOffset=False));grid(ax,"both")
    for ax in list(axes.flat)[len(use):]: ax.axis("off")
    fig.suptitle(f"Test {i}",fontweight="bold",fontsize=13)
    fig.supylabel("Calibration error (NRMSEΔ)",x=.012)
    fig.supxlabel("Parameter value",y=.035)
    return fig

def main():
    parser=argparse.ArgumentParser();parser.add_argument("input",type=Path);parser.add_argument("output",type=Path)
    a=parser.parse_args();dest=a.output;sup=dest/"Figures_AppendixB";sup.mkdir(parents=True,exist_ok=True)
    data=load(a.input);tab=diagnostics(data)
    tab.to_csv(dest/"Table_B4_spearman_by_test_candidate_level.csv",index=False,na_rep="NA")
    tab[tab.test=="Test 4"].sort_values("abs_rho",ascending=False).to_csv(dest/"Figure5_Test4_spearman_values.csv",index=False,na_rep="NA")
    stem=dest/"Fig_nearoptimal_Test4_parameter_ranges_PATCHWORK";ranges(data[4],stem)
    for ext in ["pdf","png"]:
        shutil.copyfile(stem.with_suffix("."+ext),sup/f"Figure_B6_nearoptimal_parameter_ranges_Test4.{ext}")
    fig5(tab,dest/"Figure_5_Test4_lollipop_spearman")
    b4(tab,sup/"Figure_B4_lollipop_spearman")
    for i,d in data.items():
        save(scatter(d,i),sup/f"Figure_B5.{i}_scatter_loess")
    print("All 4 histories, 34 applicable marginal associations, and 40 Test 4 near-optimal candidates rendered.")
if __name__=="__main__": main()
