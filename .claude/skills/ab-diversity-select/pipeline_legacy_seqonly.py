#!/usr/bin/env python
"""Generic validation + diversity-selection + visualization pipeline.
Reads config.py for the case-specific settings. Produces:
  validation_report.txt, selected.csv, substitutions_selected.csv,
  distance_matrix.csv, cluster_assignments.csv, selection.json, state.json,
  fig1_dendrogram.png, fig2_distance_heatmap.png, fig3_mds_map.png
  (+ fig4_dendrogram_close.png when a close/diverse split is requested).
"""
import csv, json, itertools
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from anarci import anarci
from scipy.cluster.hierarchy import linkage, fcluster, dendrogram, cut_tree
from scipy.spatial.distance import squareform
from sklearn.manifold import MDS
import config as _cfg
CSV,REF_NAME,EXTRA_EXCLUDE=_cfg.CSV,_cfg.REF_NAME,_cfg.EXTRA_EXCLUDE
CASE,GATE,N_SELECT,SPLIT,TITLE=_cfg.CASE,_cfg.GATE,_cfg.N_SELECT,_cfg.SPLIT,_cfg.TITLE
# substitutions exempted from the gate (engineered levers): (chain,imgt,ref,new)
EXEMPT_SUBS=set(tuple(x) for x in getattr(_cfg,"EXEMPT_SUBS",[("H",84,"K","E")]))
def _exempt(s): return (s["chain"],s["imgt"],s["ref"],s["new"]) in EXEMPT_SUBS

# ---- amino-acid property tables --------------------------------------------
VOL=dict(G=60,A=88,S=89,C=108,D=111,P=112,N=114,T=116,E=138,V=140,Q=144,
         H=153,M=163,I=166,L=167,K=168,R=173,F=190,Y=193,W=227)
KD =dict(I=4.5,V=4.2,L=3.8,F=2.8,C=2.5,M=1.9,A=1.8,G=-0.4,T=-0.7,S=-0.8,
         W=-0.9,Y=-1.3,P=-1.6,H=-3.2,E=-3.5,Q=-3.5,D=-3.5,N=-3.5,K=-3.9,R=-4.5)
POS=set("KRH"); NEG=set("DE"); NONPOLAR=set("AVLIMFWGP")
def charge(a): return 1 if a in POS else (-1 if a in NEG else 0)
def size_class(a):
    v=VOL[a]; return "small" if v<120 else ("medium" if v<=160 else "large")
def hydro_class(a):
    k=KD[a]; return "hydrophobic" if k>0 else ("hydrophilic" if k<-2 else "neutral")
def polarity_class(a): return "nonpolar" if a in NONPOLAR else "polar"
def classify_sub(r,n):
    f=[]
    if charge(r)!=charge(n):
        f.append("charge(%s->%s)"%({1:'+',0:'0',-1:'-'}[charge(r)],
                                   {1:'+',0:'0',-1:'-'}[charge(n)]))
    if size_class(r)!=size_class(n):
        f.append("size(%s->%s,%+dA3)"%(size_class(r),size_class(n),VOL[n]-VOL[r]))
    hr,hn=hydro_class(r),hydro_class(n)
    if hr!=hn and {hr,hn}=={"hydrophobic","hydrophilic"}:
        f.append("hydrophobicity(%s->%s)"%(hr,hn))
    if polarity_class(r)!=polarity_class(n):
        f.append("polarity(%s->%s)"%(polarity_class(r),polarity_class(n)))
    return f
def region_of(i):
    if 1<=i<=26: return "FR1"
    if 27<=i<=38: return "CDR1"
    if 39<=i<=55: return "FR2"
    if 56<=i<=65: return "CDR2"
    if 66<=i<=104: return "FR3"
    if 105<=i<=117: return "CDR3"
    return "FR4"
VERNIER=set([4]+list(range(27,37))+[41,42,52,53,55,84,94,118])
DE_LOOP=set(range(81,90))
IFACE_H=set([39,44,45,47,50,55,91,93,103,105])
IFACE_L=set([38,43,44,46,49,50,55,87,98,105])
def crit_tags(i,ch):
    t=[]
    if i in VERNIER: t.append("Vernier")
    if i in DE_LOOP: t.append("DE-loop")
    if (ch=="H" and i in IFACE_H) or (ch=="L" and i in IFACE_L):
        t.append("VH-VL-interface")
    return t
def number(seq,tag):
    r=anarci([(tag,seq)],scheme="imgt",output=False)
    dom=r[0][0][0][0]; out=[]; i=0
    for (pos,ins),aa in dom:
        if aa=="-": continue
        out.append((i,pos,ins)); i+=1
    return out
def severity(s):
    w=0
    for p in s["props"]:
        if p.startswith("charge"): w+=3
        elif p.startswith("hydrophob"): w+=3
        elif p.startswith("size"):
            w+=2 if ("small->large" in p or "large->small" in p) else 1
        elif p.startswith("polarity"): w+=1
    if s["critical"]: w*=(1+len(s["critical"]))
    return w
def is_risky(p):
    return (p.startswith(("charge","hydrophob"))
            or "small->large" in p or "large->small" in p)

# ---- load + analyse --------------------------------------------------------
rows=list(csv.DictReader(open(CSV)))
ref=[r for r in rows if r["name"]==REF_NAME][0]
excl=set([REF_NAME])|set(EXTRA_EXCLUDE)
cands=[r for r in rows if r["name"] not in excl]
print("[%s] reference=%s | candidates=%d"%(CASE,REF_NAME,len(cands)))
REF_VH,REF_VL=ref["VH"],ref["VL"]
mapH,mapL=number(REF_VH,"H"),number(REF_VL,"L")
assert len(mapH)==len(REF_VH) and len(mapL)==len(REF_VL)

def subs(rseq,cseq,imap,ch):
    assert len(rseq)==len(cseq),(ch,len(rseq),len(cseq))
    out=[]
    for idx,imgt,ins in imap:
        a,b=rseq[idx],cseq[idx]
        if a==b: continue
        out.append(dict(chain=ch,imgt=imgt,ins=ins,ref=a,new=b,
                        region=region_of(imgt),critical=crit_tags(imgt,ch),
                        props=classify_sub(a,b)))
    return out

analysis={}
for r in cands:
    sH=subs(REF_VH,r["VH"],mapH,"H"); sL=subs(REF_VL,r["VL"],mapL,"L")
    al=sH+sL
    for s in al: s["severity"]=severity(s)
    cr=[s for s in al if s["critical"]]
    analysis[r["name"]]=dict(VH=r["VH"],VL=r["VL"],source=r.get("source",""),
        CNN_H=float(r["CNN_H"]),CNN_L=float(r["CNN_L"]),CNN_P=float(r["CNN_P"]),
        ABB=float(r["ABB_confidence"]),mut=int(r["mutations_from_original"]),
        subs=al,n_sub=len(al),n_crit=len(cr),
        risk_score=sum(s["severity"] for s in al),
        crit_risk=sum(s["severity"] for s in cr))

names=[r["name"] for r in cands]
def disq(n):
    out=[]
    for s in analysis[n]["subs"]:
        if not s["critical"]: continue
        if _exempt(s): continue            # engineered-lever exemption (EXEMPT_SUBS)
        rk=[p for p in s["props"] if is_risky(p)]
        if rk: out.append((s,rk))
    return out
gate={n:disq(n) for n in names}

# ---- gate ------------------------------------------------------------------
if GATE=="hard":
    survivors=sorted(n for n in names if not gate[n])
    failed=sorted(n for n in names if gate[n])
else:                                       # soft
    survivors=sorted(names); failed=[]
print("GATE=%s -> survivors=%d failed=%d"%(GATE,len(survivors),len(failed)))

def hamming(a,b):
    A,B=analysis[a],analysis[b]
    return (sum(x!=y for x,y in zip(A["VH"],B["VH"]))
           +sum(x!=y for x,y in zip(A["VL"],B["VL"])))
def struct_key(n):
    a=analysis[n]
    return (len(gate[n]),a["crit_risk"],a["risk_score"],-a["CNN_P"],a["mut"])
def ward_clusters(pool,k):
    P=sorted(pool); m=len(P)
    if m<=k: return {i+1:[P[i]] for i in range(m)}
    M=np.zeros((m,m))
    for i,j in itertools.combinations(range(m),2):
        M[i,j]=M[j,i]=hamming(P[i],P[j])
    Z=linkage(squareform(M),method="ward")
    lab=cut_tree(Z,n_clusters=k).flatten()   # exactly k clusters (tie-safe)
    cl={}
    for n,l in zip(P,lab): cl.setdefault(int(l)+1,[]).append(n)
    for l in cl: cl[l]=sorted(cl[l],key=struct_key)
    return cl

# ---- selection -------------------------------------------------------------
def kw(n,k): return k in n.lower()
if SPLIT:
    cl_kw,dv_kw=SPLIT["close_kw"],SPLIT["diverse_kw"]
    nc,nd=SPLIT["n_close"],SPLIT["n_diverse"]
    close=[n for n in survivors if kw(n,cl_kw)]
    diverse=[n for n in survivors if kw(n,dv_kw)]
    close_cl=ward_clusters(close,nc)
    diverse_cl=ward_clusters(diverse,nd)
    close_sel=[close_cl[l][0] for l in sorted(close_cl)]
    diverse_sel=[diverse_cl[l][0] for l in sorted(diverse_cl)]
    selected=close_sel+diverse_sel
    clusters={"close":close_cl,"diverse":diverse_cl}
else:
    clusters=ward_clusters(survivors,N_SELECT)
    selected=[clusters[l][0] for l in sorted(clusters)]

def mindist(n,pool): return min(hamming(n,o) for o in pool if o!=n)
selected=sorted(selected,key=lambda n:-mindist(n,selected))
alld=[hamming(a,b) for a,b in itertools.combinations(selected,2)]
print("SELECTED %d | pairwise Hamming min %d mean %.1f max %d"%(
      len(selected),min(alld),sum(alld)/len(alld),max(alld)))

# ---- write report ----------------------------------------------------------
L=[]
def P(*x): L.append(" ".join(str(i) for i in x))
P("="*80); P(TITLE+" - VALIDATION & DIVERSITY SELECTION"); P("="*80)
P("Reference: %s    Pool: %d candidates"%(REF_NAME,len(names)))
P("Workflow: structural-integrity gate (%s) -> Ward clustering -> structurally-"%GATE)
P("best representative per similarity cluster.")
P("Critical regions (IMGT): Vernier 4,27-36,41,42,52,53,55,84,94,118 | DE-loop")
P("  81-89 | VH-VL interface H:39,44,45,47,50,55,91,93,103,105 L:38,43,44,46,49,")
P("  50,55,87,98,105.  'risky' = charge / hydrophobic<->hydrophilic / extreme")
P("  small<->large size swing in a critical region.  VH-84 K->E exempt.")
P("'structurally best' = fewest risky-critical subs, then crit_risk, then total")
P("  risk, then CNN_P, then mutations.")
P("")
if GATE=="hard":
    P("-"*80); P("GATE: %d/%d pass, %d FAIL"%(len(survivors),len(names),len(failed)))
    P("-"*80)
    for n in failed:
        d="; ".join("%s%d %s->%s [%s: %s]"%(s["chain"],s["imgt"],s["ref"],s["new"],
              "|".join(s["critical"]),", ".join(rk)) for s,rk in gate[n])
        P("  %s  excluded - %s"%(n,d))
    P("")
else:
    rc=[len(gate[n]) for n in names]
    P("-"*80)
    P("SOFT GATE: all %d retained; risky-critical-sub count %d-%d (hard gate vs"%(
      len(names),min(rc),max(rc)))
    P("  this reference would drop too many - humanization changes critical-region")
    P("  residues to human germline by design).")
    P("-"*80); P("")

def cluster_block(title,cldict):
    P("-"*80); P(title); P("-"*80)
    for l in sorted(cldict):
        mem=cldict[l]
        P("")
        P("Cluster %s  (%d member%s):"%(l,len(mem),"s" if len(mem)>1 else ""))
        for m in mem:
            a=analysis[m]
            mk="  <== SELECTED" if m in selected else ""
            P("   %-26s risky-crit=%-2d crit_risk=%-3d total_risk=%-3d CNN_P=%.3f mut=%-3d%s"%(
              m,len(gate[m]),a["crit_risk"],a["risk_score"],a["CNN_P"],a["mut"],mk))
    P("")
if SPLIT:
    cluster_block("CLOSE HALF - %d candidates -> %d clusters"%(
        len(close),len(close_cl)),close_cl)
    cluster_block("DIVERSE HALF - %d candidates -> %d clusters"%(
        len(diverse),len(diverse_cl)),diverse_cl)
else:
    cluster_block("%d SIMILARITY CLUSTERS -> structurally-best per cluster"%len(clusters),
                  clusters)

P("-"*80); P("FINAL %d  (ranked by uniqueness = min Hamming to the rest)"%len(selected))
P("-"*80)
P("Pairwise Hamming (VH+VL): min %d  mean %.1f  max %d"%(
  min(alld),sum(alld)/len(alld),max(alld)))
P("")
P("%-26s %-9s %-7s %-7s %-6s %-9s %-7s %-5s"%(
  "name","class","minHam","n_subs","n_crit","riskyCrit","CNN_P","mut"))
def klass(n):
    if not SPLIT: return "-"
    return "close" if kw(n,SPLIT["close_kw"]) else "diverse"
for n in selected:
    a=analysis[n]
    P("%-26s %-9s %-7d %-7d %-6d %-9d %-7.3f %-5d"%(
      n,klass(n),mindist(n,selected),a["n_sub"],a["n_crit"],len(gate[n]),
      a["CNN_P"],a["mut"]))
P("")
P("="*80); P("PER-CANDIDATE STRUCTURAL VALIDATION - all substitutions vs "+REF_NAME)
P("="*80)
for n in selected:
    a=analysis[n]
    P("")
    P(">>> %s  (%s) | %d subs | CNN_P %.3f | ABB %.3f A | mut %d"%(
      n,klass(n),a["n_sub"],a["CNN_P"],a["ABB"],a["mut"]))
    P("    VH: %s"%a["VH"]); P("    VL: %s"%a["VL"])
    cr=[s for s in a["subs"] if s["critical"]]
    P("    %d substitutions; %d in critical regions:"%(a["n_sub"],len(cr)))
    for s in sorted(cr,key=lambda x:(x["chain"],x["imgt"])):
        rk=[x for x in s["props"] if is_risky(x)]
        ex=_exempt(s)
        if rk and ex: v="accepted (exempted engineered lever)"
        elif rk:      v="HIGHER RISK - "+", ".join(rk)
        else:         v="low risk - "+("; ".join(s["props"]) or "conservative")
        P("      %s%-4d %s->%s  [%-22s]  %s"%(s["chain"],s["imgt"],s["ref"],s["new"],
          "|".join(s["critical"]),v))
open("validation_report.txt","w").write("\n".join(L))

# ---- CSVs ------------------------------------------------------------------
allc=sorted(analysis)
with open("selected.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["rank","name","class","source","VH","VL","CNN_H",
      "CNN_L","CNN_P","ABB_confidence","mut_from_ref","n_substitutions",
      "n_critical_region_subs","n_risky_critical_subs","crit_risk_score"])
    for i,n in enumerate(selected,1):
        a=analysis[n]
        w.writerow([i,n,klass(n),a["source"],a["VH"],a["VL"],a["CNN_H"],a["CNN_L"],
          a["CNN_P"],a["ABB"],a["mut"],a["n_sub"],a["n_crit"],len(gate[n]),a["crit_risk"]])
with open("substitutions_selected.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["candidate","class","chain","imgt_pos","ref_aa",
      "new_aa","region","critical_regions","property_changes","risky","severity"])
    for n in selected:
        for s in sorted(analysis[n]["subs"],key=lambda x:(x["chain"],x["imgt"])):
            rk=[x for x in s["props"] if is_risky(x)]
            isrc=bool(s["critical"] and rk and not _exempt(s))
            w.writerow([n,klass(n),s["chain"],str(s["imgt"])+s["ins"].strip(),
              s["ref"],s["new"],s["region"],"|".join(s["critical"]) or "-",
              "; ".join(s["props"]) or "conservative (no class change)",
              "YES" if isrc else "",s["severity"]])
# distance matrix + cluster assignment
M=np.zeros((len(allc),len(allc)))
for i,j in itertools.combinations(range(len(allc)),2):
    M[i,j]=M[j,i]=hamming(allc[i],allc[j])
with open("distance_matrix.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow([""]+allc)
    for i,nm in enumerate(allc): w.writerow([nm]+[int(M[i,j]) for j in range(len(allc))])
if SPLIT:
    cl_of={m:("close-%d"%l) for l,mem in close_cl.items() for m in mem}
    cl_of.update({m:("diverse-%d"%l) for l,mem in diverse_cl.items() for m in mem})
else:
    cl_of={m:str(l) for l,mem in clusters.items() for m in mem}
    for n in failed: cl_of[n]="FAILED-GATE"
with open("cluster_assignments.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["cluster","candidate","class","gate","selected",
      "CNN_P","ABB","mut","n_risky_critical_subs","crit_risk"])
    for n in sorted(allc,key=lambda x:(cl_of.get(x,"z"),x)):
        a=analysis[n]
        w.writerow([cl_of.get(n,"?"),n,klass(n),
          "fail" if n in failed else "pass","YES" if n in selected else "",
          a["CNN_P"],a["ABB"],a["mut"],len(gate[n]),a["crit_risk"]])

json.dump(dict(case=CASE,reference=REF_NAME,gate=GATE,
   survivors=survivors,failed=failed,selected=selected,
   clusters=(cl_of),
   pairwise=dict(min=min(alld),mean=round(sum(alld)/len(alld),1),max=max(alld))),
   open("selection.json","w"),indent=1)

# ============ VISUALIZATIONS ===============================================
cmap=plt.get_cmap("tab20")
# ---- FIG 1: dendrogram -----------------------------------------------------
pool_for_tree=survivors if GATE=="hard" else allc
Pn=sorted(pool_for_tree); m=len(Pn)
Mt=np.zeros((m,m))
for i,j in itertools.combinations(range(m),2):
    Mt[i,j]=Mt[j,i]=hamming(Pn[i],Pn[j])
Z=linkage(squareform(Mt),method="ward")
kk=N_SELECT if not SPLIT else 10
thr=(Z[-(kk-1),2]+Z[-kk,2])/2
fig,ax=plt.subplots(figsize=(11,max(8,m*0.32)))
dendrogram(Z,orientation="left",labels=Pn,color_threshold=thr,
           above_threshold_color="#bbbbbb",ax=ax)
ax.axvline(thr,ls="--",c="red",lw=1)
sub=("%d-survivor"%len(survivors)) if GATE=="hard" else "all-candidate"
ax.set_title("%s - Ward clustering (%s set)\nred line = %d-cluster cut; "
             "* = selected in the final %d"%(TITLE,sub,kk,len(selected)),fontsize=10)
ax.set_xlabel("VH+VL Hamming distance")
ax.set_yticklabels([(t.get_text()+"  *" if t.get_text() in selected else t.get_text())
                    for t in ax.get_ymajorticklabels()],fontsize=7)
for t in ax.get_ymajorticklabels():
    nm=t.get_text().replace("  *","")
    if nm in selected: t.set_fontweight("bold")
    if SPLIT: t.set_color("#1f6feb" if kw(nm,SPLIT["close_kw"]) else "#b3541e")
plt.tight_layout(); plt.savefig("fig1_dendrogram.png",dpi=150); plt.close()

# ---- FIG 2: heatmap --------------------------------------------------------
order=dendrogram(Z,no_plot=True)["leaves"]
ordered=[Pn[i] for i in order]+sorted(failed)
idx=[allc.index(x) for x in ordered]
Mo=M[np.ix_(idx,idx)]
fig,ax=plt.subplots(figsize=(12,11))
im=ax.imshow(Mo,cmap="viridis_r")
ax.set_xticks(range(len(ordered))); ax.set_yticks(range(len(ordered)))
ax.set_xticklabels(ordered,rotation=90,fontsize=5)
ax.set_yticklabels(ordered,fontsize=5)
for i,nm in enumerate(ordered):
    c="#b3261e" if nm in failed else ("#000000" if nm in selected else "#555555")
    for tl in (ax.get_xticklabels()[i],ax.get_yticklabels()[i]):
        tl.set_color(c)
        if nm in selected: tl.set_fontweight("bold")
if failed:
    b=len(Pn)-0.5
    ax.axhline(b,color="red",lw=1.2); ax.axvline(b,color="red",lw=1.2)
cb=plt.colorbar(im,ax=ax,fraction=0.046,pad=0.04)
cb.set_label("VH+VL Hamming distance")
ax.set_title("%s - pairwise distance heatmap (dark=similar, bright=far)\n"
             "ordered by dendrogram; bold = selected"%TITLE
             +("; red labels = gate-failed" if failed else ""),fontsize=10)
plt.tight_layout(); plt.savefig("fig2_distance_heatmap.png",dpi=150); plt.close()

# ---- FIG 3: MDS map --------------------------------------------------------
emb=MDS(n_components=2,dissimilarity="precomputed",random_state=0,
        normalized_stress="auto").fit_transform(M)
fig,ax=plt.subplots(figsize=(11,9))
# colour by cluster id
clu_ids=sorted(set(cl_of.get(n,"x") for n in allc if cl_of.get(n)!="FAILED-GATE"))
cmap2={c:cmap(i%20) for i,c in enumerate(clu_ids)}
for i,nm in enumerate(allc):
    if nm in failed:
        ax.scatter(emb[i,0],emb[i,1],c="#cccccc",marker="x",s=70,linewidths=1.6,zorder=1)
        continue
    c=cmap2.get(cl_of.get(nm),"#888888")
    mk=("o" if (not SPLIT or kw(nm,SPLIT["close_kw"])) else "^")
    sel=nm in selected
    ax.scatter(emb[i,0],emb[i,1],c=[c],marker=mk,s=230 if sel else 70,
               edgecolors="black" if sel else "none",
               linewidths=1.8 if sel else 0,zorder=3 if sel else 2)
    if sel:
        ax.annotate(nm,(emb[i,0],emb[i,1]),fontsize=5,
                    xytext=(4,4),textcoords="offset points")
leg=[Line2D([0],[0],marker="o",color="w",markerfacecolor="gray",ms=11,
            markeredgecolor="black",label="selected")]
if SPLIT:
    leg=[Line2D([0],[0],marker="o",color="w",markerfacecolor="gray",ms=8,label="close"),
         Line2D([0],[0],marker="^",color="w",markerfacecolor="gray",ms=8,label="diverse")]+leg
if failed:
    leg.append(Line2D([0],[0],marker="x",color="#999999",ms=8,lw=0,
                      label="gate-failed (%d)"%len(failed)))
ax.legend(handles=leg,loc="best",fontsize=8)
ax.set_title("%s - 2D map (MDS on VH+VL Hamming distance)\ncolour = cluster"%TITLE,
             fontsize=10)
ax.set_xlabel("MDS dim 1"); ax.set_ylabel("MDS dim 2")
plt.tight_layout(); plt.savefig("fig3_mds_map.png",dpi=150); plt.close()

# ---- FIG 4: close-only dendrogram (split cases) ---------------------------
if SPLIT:
    Cc=sorted(close); mc=len(Cc)
    Mc=np.zeros((mc,mc))
    for i,j in itertools.combinations(range(mc),2):
        Mc[i,j]=Mc[j,i]=hamming(Cc[i],Cc[j])
    Zc=linkage(squareform(Mc),method="ward")
    t5=(Zc[-(SPLIT["n_close"]-1),2]+Zc[-SPLIT["n_close"],2])/2
    fig,ax=plt.subplots(figsize=(9,max(6,mc*0.32)))
    dendrogram(Zc,orientation="left",labels=Cc,color_threshold=t5,
               above_threshold_color="#bbbbbb",ax=ax)
    ax.axvline(t5,ls="--",c="red",lw=1)
    ax.set_title("%s - close half only, %d-cluster cut"%(TITLE,SPLIT["n_close"]),
                 fontsize=10)
    ax.set_xlabel("VH+VL Hamming distance")
    ax.set_yticklabels([(t.get_text()+"  *" if t.get_text() in selected
                         else t.get_text()) for t in ax.get_ymajorticklabels()],
                       fontsize=7)
    plt.tight_layout(); plt.savefig("fig4_dendrogram_close.png",dpi=150); plt.close()

json.dump(dict(task="%s validation+selection"%CASE,reference=REF_NAME,gate=GATE,
   selected=selected,n_selected=len(selected),
   pairwise=dict(min=min(alld),mean=round(sum(alld)/len(alld),1),max=max(alld)),
   key_files=["validation_report.txt","selected.csv","substitutions_selected.csv",
     "distance_matrix.csv","cluster_assignments.csv","selection.json",
     "fig1_dendrogram.png","fig2_distance_heatmap.png","fig3_mds_map.png"]
     +(["fig4_dendrogram_close.png"] if SPLIT else [])),
   open("state.json","w"),indent=1)
print("DONE - wrote report, CSVs, figures.")
