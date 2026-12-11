"""
PREV_RISQUE – Tableau de bord des risques naturels par commune (France entière)
ENSAR A2 Science des Données – Bureau d'études 2026-2027 – Livrable 3

Lancement :  streamlit run app.py
Fichiers attendus (chemins modifiables dans la barre latérale ou via variables d'environnement) :
  data/clean/base_communes_v3_qualifiee.csv   (obligatoire)
  data/clean/catnat_commune_annee.csv         (facultatif : séries temporelles)
  data/raw/contours/communes-1000m.geojson    (facultatif : uniquement pour les noms de communes)
  data/clean/catnat_par_commune_propre.csv    (facultatif : noms de communes, solution de repli)
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ----------------------------------------------------------------------------------------------
# Configuration générale
# ----------------------------------------------------------------------------------------------
st.set_page_config(page_title="PREV_RISQUE · Risques par commune", page_icon="🗺️",
                   layout="wide", initial_sidebar_state="expanded")

NAVY, TEAL, AMBER, RED, GREY = "#14213D", "#1F8A8A", "#F4A261", "#E76F51", "#8A94A6"
DATA_DIR = Path(os.environ.get("PREV_DATA", "data"))
F_BASE = next((p for p in (DATA_DIR / "clean" / "base_communes_v3_qualifiee.csv",
                           DATA_DIR / "clean" / "base_communes_v3_qualifiee.csv.gz") if p.exists()),
              DATA_DIR / "clean" / "base_communes_v3_qualifiee.csv")   # le .csv.gz (compressé) est accepté
F_SERIE = DATA_DIR / "clean" / "catnat_commune_annee.csv"
F_GEOJSON = DATA_DIR / "raw" / "contours" / "communes-1000m.geojson"
F_NOMS = DATA_DIR / "clean" / "catnat_par_commune_propre.csv"
F_NOMS2 = DATA_DIR / "clean" / "catnat_agrege_communes.csv"

REGIONS = {"01": "Guadeloupe", "02": "Martinique", "03": "Guyane", "04": "La Réunion", "06": "Mayotte",
           "11": "Île-de-France", "24": "Centre-Val de Loire", "27": "Bourgogne-Franche-Comté",
           "28": "Normandie", "32": "Hauts-de-France", "44": "Grand Est", "52": "Pays de la Loire",
           "53": "Bretagne", "75": "Nouvelle-Aquitaine", "76": "Occitanie",
           "84": "Auvergne-Rhône-Alpes", "93": "Provence-Alpes-Côte d'Azur", "94": "Corse"}

TYPES = {"inondation": ("Inondation", "#2A7DE1"), "secheresse": ("Sécheresse", "#E9A23B"),
         "mouvement_terrain": ("Mouvement de terrain", "#8C6A4F"),
         "tempete_submersion": ("Tempête / submersion", "#7B6CF6"),
         "neige_avalanche": ("Neige / avalanche", "#7FB7D6"), "grele": ("Grêle", "#5FB49C"),
         "seisme": ("Séisme", "#D1495B"), "autre": ("Autre", "#9AA5B1")}
TYPE_COLOR = {v[0]: v[1] for v in TYPES.values()}

st.markdown(f"""
<style>
.block-container {{ padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px; }}
h1, h2, h3 {{ color: {NAVY}; letter-spacing: -0.01em; }}
.hero {{ background: linear-gradient(120deg, {NAVY} 0%, #1d3557 55%, {TEAL} 130%);
         border-radius: 18px; padding: 22px 28px; color: white; margin-bottom: 14px; }}
.hero h1 {{ color: white; margin: 0; font-size: 1.9rem; }}
.hero p  {{ margin: 4px 0 0 0; opacity: .85; font-size: .95rem; }}
.kpi {{ background: white; border-radius: 14px; padding: 14px 18px; border: 1px solid #E3E8EF;
        box-shadow: 0 1px 3px rgba(20,33,61,.06); height: 100%; }}
.kpi .v {{ font-size: 1.75rem; font-weight: 700; color: {NAVY}; line-height: 1.1; }}
.kpi .l {{ font-size: .78rem; color: {GREY}; text-transform: uppercase; letter-spacing: .06em; }}
.kpi .s {{ font-size: .8rem; color: {TEAL}; margin-top: 2px; }}
.kpi.warn .v {{ color: {RED}; }}
.note {{ background: #FFF6EC; border-left: 4px solid {AMBER}; padding: 10px 14px; border-radius: 6px;
         font-size: .88rem; color: #5b4630; }}
div[data-testid="stTabs"] button p {{ font-size: 1rem; font-weight: 600; }}
section[data-testid="stSidebar"] {{ border-right: 1px solid #E3E8EF; }}
</style>""", unsafe_allow_html=True)


def kpi(col, label, value, sub="", warn=False):
    col.markdown(f'<div class="kpi {"warn" if warn else ""}"><div class="l">{label}</div>'
                 f'<div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def fmt(n, d=0):
    if pd.isna(n):
        return "–"
    return f"{n:,.{d}f}".replace(",", " ").replace(".", ",")


def style(fig, h=420, legend=True):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, Segoe UI, sans-serif", color=NAVY),
                      showlegend=legend, legend=dict(orientation="h", y=-0.18),
                      title=dict(font=dict(size=15)))
    fig.update_xaxes(gridcolor="#E9EDF3", zeroline=False)
    fig.update_yaxes(gridcolor="#E9EDF3", zeroline=False)
    return fig


# ----------------------------------------------------------------------------------------------
# Chargement et préparation des données
# ----------------------------------------------------------------------------------------------
def pct(s: pd.Series) -> pd.Series:
    """Rang percentile (0-100). Les valeurs manquantes prennent la valeur médiane (50)."""
    return (s.rank(pct=True) * 100).fillna(50)


def pick(df, base):
    """Préfère la version winsorisée (_w) ou imputée (_imp_w, _imp) quand elle existe."""
    for suf in ("_imp_w", "_w", "_imp", ""):
        if base + suf in df.columns:
            return df[base + suf]
    return pd.Series(np.nan, index=df.index)


@st.cache_data(show_spinner="Chargement de la base communale…")
def charger_base(path: str):
    df = pd.read_csv(path, dtype={"code_insee": str, "dep_code": str, "reg_code": str, "epci_code": str},
                     low_memory=False)
    df["code_insee"] = df["code_insee"].str.zfill(5)
    df["dep_code"] = df["dep_code"].fillna(df["code_insee"].str[:2]).astype(str).str.zfill(2)
    # Correction du zéro initial perdu sur reg_code (DROM) : "1" -> "01"
    df["reg_code"] = (df["reg_code"].astype(str).str.replace(r"\.0$", "", regex=True)
                      .replace({"nan": np.nan}).str.zfill(2))
    df["region"] = df["reg_code"].map(REGIONS).fillna("Non renseignée")
    df["metropole"] = ~df["code_insee"].str.startswith("97") & ~df["code_insee"].str.startswith("98")
    for c in ["latitude_centre", "longitude_centre", "pop"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _signature(*paths):
    """Change quand un fichier apparaît ou est modifié : évite de garder en cache un résultat vide."""
    return tuple((str(p), Path(p).stat().st_mtime if Path(p).exists() else 0) for p in paths)


@st.cache_data(show_spinner="Recherche des noms de communes…")
def charger_noms(sig):
    paths = [Path(x[0]) for x in sig]
    geo, csvs = paths[0], paths[1:]
    if geo.exists():
        try:
            with open(geo, encoding="utf-8") as f:
                gj = json.load(f)
            return pd.Series({str(ft["properties"].get("code")).zfill(5): ft["properties"].get("nom")
                              for ft in gj["features"]})
        except Exception:
            pass
    for c in csvs:
        if c.exists():
            d = pd.read_csv(c, dtype={"code_commune": str})
            if {"code_commune", "libelle_commune"} <= set(d.columns):
                d["code_commune"] = d["code_commune"].str.zfill(5)
                return d.drop_duplicates("code_commune").set_index("code_commune")["libelle_commune"]
    return pd.Series(dtype=str)


@st.cache_data(show_spinner="Chargement des arrêtés CatNat…")
def charger_serie(path: str):
    if not Path(path).exists():
        return None
    d = pd.read_csv(path, dtype={"code_commune": str})
    d["code_commune"] = d["code_commune"].str.zfill(5)
    d["type"] = d["categorie_risque"].map(lambda k: TYPES.get(k, (k, ""))[0])
    return d


@st.cache_data(show_spinner="Calcul des indicateurs…")
def calculer_indicateurs(df: pd.DataFrame, alpha: float, seuil: int, w_catnat: float, w_ddrm: float, w_ppr: float):
    d = df.copy()
    ppr = (d.get("nb_pprn_opposable", 0).fillna(0) + d.get("nb_pprt_opposable", 0).fillna(0)
           + d.get("nb_pprm_opposable", 0).fillna(0))
    d["ppr_total"] = ppr
    cat10 = d["catnat_10ans"].fillna(0) if "catnat_10ans" in d else d["total_catnat"].fillna(0)
    ddrm = d["ddrm_nb_familles"].fillna(0) if "ddrm_nb_familles" in d else pd.Series(0, index=d.index)
    d["p_catnat"], d["p_ddrm"], d["p_ppr"] = pct(cat10), pct(ddrm), pct(ppr)
    wsum = max(w_catnat + w_ddrm + w_ppr, 1e-9)
    d["exposition"] = (w_catnat * d["p_catnat"] + w_ddrm * d["p_ddrm"] + w_ppr * d["p_ppr"]) / wsum

    nv = pick(d, "niveau_vie_median")
    d["p_age"] = pct(pick(d, "part_75_plus"))
    d["p_pauvre"] = pct(-nv)                       # niveau de vie bas = plus vulnérable
    d["p_dens"] = pct(pick(d, "densite"))
    d["p_pop"] = pct(d["pop"])
    d["vulnerabilite"] = 0.35 * d["p_age"] + 0.30 * d["p_pauvre"] + 0.35 * d["p_dens"]

    d["score_priorite"] = alpha * d["exposition"] + (1 - alpha) * d["vulnerabilite"]
    ref = d.loc[d["metropole"], "score_priorite"]
    d["prioritaire"] = d["score_priorite"] >= ref.quantile(1 - seuil / 100)
    d["statut"] = np.where(d["prioritaire"], "Prioritaire", "Autre")
    return d


# ----------------------------------------------------------------------------------------------
# Barre latérale : sources, paramètres, filtres
# ----------------------------------------------------------------------------------------------
st.sidebar.markdown(f"### 🗺️ PREV_RISQUE")
st.sidebar.caption("ENSAR A2 SD · Bureau d'études 2026-2027")

if not F_BASE.exists():
    st.error(f"Fichier introuvable : `{F_BASE}`. Place la base dans `data/clean/` (voir README) "
             "ou définis la variable d'environnement `PREV_DATA`.")
    st.stop()

base = charger_base(str(F_BASE))
noms = charger_noms(_signature(F_GEOJSON, F_NOMS, F_NOMS2))
serie = charger_serie(str(F_SERIE))
base["commune"] = base["code_insee"].map(noms).fillna(base["code_insee"])

with st.sidebar.expander("⚙️ Score de priorité", expanded=False):
    alpha = st.slider("Poids de l'exposition (vs vulnérabilité)", 0.0, 1.0, 0.6, 0.05)
    w_catnat = st.slider("CatNat 10 ans", 0.0, 1.0, 0.5, 0.05)
    w_ddrm = st.slider("Risques recensés (DDRM)", 0.0, 1.0, 0.25, 0.05)
    w_ppr = st.slider("PPR opposables", 0.0, 1.0, 0.25, 0.05)
    seuil = st.slider("Part de communes « prioritaires » (%)", 1, 30, 10)

df_all = calculer_indicateurs(base, alpha, seuil, w_catnat, w_ddrm, w_ppr)

st.sidebar.markdown("#### Filtres")
metro_only = st.sidebar.toggle("Métropole uniquement", value=True)
d = df_all[df_all["metropole"]] if metro_only else df_all
regs = st.sidebar.multiselect("Région", sorted(d["region"].unique()))
if regs:
    d = d[d["region"].isin(regs)]
deps = st.sidebar.multiselect("Département", sorted(d["dep_code"].unique()))
if deps:
    d = d[d["dep_code"].isin(deps)]
pmin, pmax = int(d["pop"].min(skipna=True)), int(d["pop"].max(skipna=True))
pop_range = st.sidebar.slider("Population", 0, max(pmax, 1), (0, max(pmax, 1)), step=max(pmax // 200, 1))
d = d[d["pop"].fillna(0).between(*pop_range)]
statut = st.sidebar.radio("Statut", ["Toutes", "Prioritaires", "Autres"], horizontal=True)
if statut != "Toutes":
    d = d[d["prioritaire"] == (statut == "Prioritaires")]
masquer_impute = st.sidebar.toggle("Exclure les communes à valeurs imputées", value=False,
                                   help="Retire les communes dont le niveau de vie ou le relief a été imputé.")
if masquer_impute:
    for f in ("niveau_vie_manquant", "relief_impute"):
        if f in d:
            d = d[~d[f].fillna(False).astype(bool)]

if d.empty:
    st.warning("Aucune commune ne correspond aux filtres choisis.")
    st.stop()

# ----------------------------------------------------------------------------------------------
# En-tête + KPI
# ----------------------------------------------------------------------------------------------
st.markdown(f"""<div class="hero"><h1>Risques naturels par commune</h1>
<p>Base unifiée de {fmt(len(base))} communes (COG 2026) · CatNat, DDRM, PPR, AZI, DICRIM, occupation du sol, population</p></div>""",
            unsafe_allow_html=True)

k = st.columns(5)
kpi(k[0], "Communes affichées", fmt(len(d)), f"sur {fmt(len(df_all))}")
kpi(k[1], "Habitants concernés", fmt(d["pop"].sum()), f"{fmt(100 * d['pop'].sum() / df_all['pop'].sum(), 1)} % de la population")
kpi(k[2], "Communes prioritaires", fmt(d["prioritaire"].sum()), f"{fmt(100 * d['prioritaire'].mean(), 1)} % de la sélection", warn=True)
kpi(k[3], "Arrêtés CatNat (total)", fmt(d["total_catnat"].sum()), f"{fmt(d['total_catnat'].median(), 0)} par commune (médiane)")
kpi(k[4], "Avec PPR opposable", fmt((d["ppr_total"] > 0).sum()), f"{fmt(100 * (d['ppr_total'] > 0).mean(), 1)} % des communes")
st.write("")

tabs = st.tabs(["Carte", "Types de risques", "Exposition × vulnérabilité",
                "Fiche commune", "Qualité des données", "Méthode"])

# ----------------------------------------------------------------------------------------------
# 1. Carte
# ----------------------------------------------------------------------------------------------
with tabs[0]:
    VARS = {"Score de priorité": "score_priorite", "Exposition": "exposition", "Vulnérabilité": "vulnerabilite",
            "Arrêtés CatNat – total": "total_catnat", "Arrêtés CatNat – 10 dernières années": "catnat_10ans",
            "Inondation": "inondation", "Sécheresse": "secheresse", "Mouvement de terrain": "mouvement_terrain",
            "Tempête / submersion": "tempete_submersion", "Familles de risques DDRM": "ddrm_nb_familles",
            "PPR opposables": "ppr_total", "Part de surface artificialisée": "clc_part_artificialise",
            "Part de personnes de 75 ans et plus": "part_75_plus", "Densité (hab/km²)": "densite"}
    VARS = {k_: v for k_, v in VARS.items() if v in d.columns}
    c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 1.2])
    var_lbl = c1.selectbox("Variable affichée", list(VARS), index=0)
    mode = c2.radio("Rendu", ["Points", "Densité"], horizontal=True)
    fond = c3.selectbox("Fond de carte", ["Clair", "Sombre", "Rues"])
    taille = c4.toggle("Taille = population", value=True)
    var = VARS[var_lbl]
    style_map = {"Clair": "carto-positron", "Sombre": "carto-darkmatter", "Rues": "open-street-map"}[fond]

    m = d.dropna(subset=["latitude_centre", "longitude_centre", var]).copy()
    m = m.sort_values(var)                                         # les valeurs fortes sont dessinées par-dessus
    lo, hi = m[var].quantile(0.02), m[var].quantile(0.98)
    if hi <= lo:
        lo, hi = m[var].min(), max(m[var].max(), m[var].min() + 1)
    m["taille"] = np.sqrt(m["pop"].fillna(0).clip(lower=1)) if taille else 1.0
    hover = {"commune": True, "dep_code": True, "pop": ":,.0f", var: ":.1f", "latitude_centre": False,
             "longitude_centre": False, "taille": False}
    scale = [[0, "#FFF3E0"], [0.35, "#F4A261"], [0.7, "#E76F51"], [1, "#6A040F"]]
    centre = dict(lat=46.6, lon=2.4)
    if mode == "Points":
        fig = px.scatter_map(m, lat="latitude_centre", lon="longitude_centre", color=var,
                             size="taille" if taille else None, size_max=16, opacity=0.78,
                             range_color=(lo, hi), color_continuous_scale=scale, hover_name="commune",
                             hover_data={k_: v for k_, v in hover.items() if k_ != "commune"} if taille else
                             {k_: v for k_, v in hover.items() if k_ not in ("commune", "taille")},
                             map_style=style_map, zoom=4.7 if metro_only else 3, center=centre)
    else:
        fig = px.density_map(m, lat="latitude_centre", lon="longitude_centre", z=var, radius=14,
                             color_continuous_scale=scale, map_style=style_map,
                             zoom=4.7 if metro_only else 3, center=centre)
    if len(regs) or len(deps):
        fig.update_layout(map=dict(center=dict(lat=m["latitude_centre"].mean(), lon=m["longitude_centre"].mean()),
                                   zoom=7 if len(deps) else 6))
    fig.update_layout(height=640, margin=dict(l=0, r=0, t=0, b=0),
                      coloraxis_colorbar=dict(title=var_lbl, len=0.6, thickness=12))
    left, right = st.columns([3.2, 1.2])
    left.plotly_chart(fig, width="stretch", config={"scrollZoom": True, "displaylogo": False})
    top = m.sort_values(var, ascending=False).head(15)[["commune", "dep_code", "pop", var]]
    top.columns = ["Commune", "Dép.", "Population", var_lbl]
    right.markdown(f"**Top 15 · {var_lbl}**")
    right.dataframe(top.style.format({"Population": "{:,.0f}", var_lbl: "{:,.1f}"}), hide_index=True,
                    height=585, width="stretch")
    st.caption("La couleur est bornée aux percentiles 2 % – 98 % pour que quelques valeurs extrêmes n'écrasent pas la lecture. "
               "Chaque point est le centre d'une commune.")

# ----------------------------------------------------------------------------------------------
# 2. Types de risques
# ----------------------------------------------------------------------------------------------
with tabs[1]:
    cols_t = [c for c in TYPES if c in d.columns]
    a, b = st.columns(2)
    nb = pd.DataFrame({"Type": [TYPES[c][0] for c in cols_t],
                       "Communes touchées": [(d[c] > 0).sum() for c in cols_t],
                       "Arrêtés": [d[c].sum() for c in cols_t]})
    f1 = px.bar(nb.sort_values("Communes touchées"), x="Communes touchées", y="Type", orientation="h",
                color="Type", color_discrete_map=TYPE_COLOR, title="Communes touchées par type d'arrêté (au moins un)")
    a.plotly_chart(style(f1, 400, False), width="stretch")
    f2 = px.pie(nb, names="Type", values="Arrêtés", hole=0.55, color="Type", color_discrete_map=TYPE_COLOR,
                title="Répartition des arrêtés par type")
    f2.update_traces(textinfo="percent", textfont_size=12)
    b.plotly_chart(style(f2, 400), width="stretch")

    st.markdown("##### Évolution dans le temps")
    if serie is None:
        st.info("Place `catnat_commune_annee.csv` dans `data/clean/` pour afficher la série temporelle.")
    else:
        excl = st.toggle("Exclure 1982, 1983 et 1999 (tempêtes nationales)", value=True)
        s = serie[serie["code_commune"].isin(d["code_insee"])]
        if excl:
            s = s[~s["annee"].isin([1982, 1983, 1999])]
        g = s.groupby(["annee", "type"], as_index=False)["nb"].sum()
        f3 = px.bar(g, x="annee", y="nb", color="type", color_discrete_map=TYPE_COLOR,
                    title="Arrêtés CatNat par année et par type (communes sélectionnées)",
                    labels={"annee": "Année", "nb": "Arrêtés", "type": "Type"})
        st.plotly_chart(style(f3, 430), width="stretch")

    st.markdown("##### Intensité par département (moyenne d'arrêtés par commune)")
    heat = d.groupby("dep_code")[cols_t].mean()
    heat = heat.loc[heat.sum(axis=1).sort_values(ascending=False).head(30).index]
    heat.columns = [TYPES[c][0] for c in heat.columns]
    f4 = px.imshow(heat.T, aspect="auto", color_continuous_scale=[[0, "#FFF8F0"], [0.5, AMBER], [1, "#6A040F"]],
                   labels=dict(color="Arrêtés / commune", x="Département", y=""))
    st.plotly_chart(style(f4, 380, False), width="stretch")
    st.caption("Les 30 départements les plus touchés dans la sélection.")

# ----------------------------------------------------------------------------------------------
# 3. Exposition × vulnérabilité
# ----------------------------------------------------------------------------------------------
with tabs[2]:
    s_ = d.sample(min(len(d), 12000), random_state=1) if len(d) > 12000 else d
    f5 = px.scatter(s_, x="exposition", y="vulnerabilite", color="statut",
                    color_discrete_map={"Prioritaire": RED, "Autre": "#B8C2D1"},
                    size=np.sqrt(s_["pop"].fillna(1).clip(lower=1)), size_max=14, opacity=0.65,
                    hover_name="commune", hover_data={"pop": ":,.0f", "score_priorite": ":.1f", "statut": False},
                    labels={"exposition": "Exposition (0-100)", "vulnerabilite": "Vulnérabilité (0-100)", "statut": ""},
                    title="Chaque commune selon son exposition aux aléas et sa vulnérabilité", render_mode="webgl")
    f5.add_vline(x=50, line_dash="dot", line_color=GREY)
    f5.add_hline(y=50, line_dash="dot", line_color=GREY)
    for (x, y, t) in [(95, 98, "Exposée et vulnérable"), (5, 98, "Vulnérable"), (95, 2, "Exposée"), (5, 2, "Peu concernée")]:
        f5.add_annotation(x=x, y=y, text=t, showarrow=False, font=dict(color=GREY, size=12),
                          xanchor="right" if x > 50 else "left")
    st.plotly_chart(style(f5, 560), width="stretch")
    st.caption(f"Taille des points = population. Score de priorité = {alpha:.2f} × exposition + {1 - alpha:.2f} × vulnérabilité ; "
               f"« prioritaires » = {seuil} % des communes de métropole ayant le score le plus élevé.")
    cc = d.sort_values("score_priorite", ascending=False).head(25)
    tab = cc[["commune", "dep_code", "pop", "total_catnat", "catnat_10ans", "ddrm_nb_familles", "ppr_total",
              "exposition", "vulnerabilite", "score_priorite"]].copy()
    tab.columns = ["Commune", "Dép.", "Population", "CatNat total", "CatNat 10 ans", "Familles DDRM", "PPR",
                   "Exposition", "Vulnérabilité", "Score"]
    st.markdown("**25 communes au score de priorité le plus élevé**")
    st.dataframe(tab.style.format({"Population": "{:,.0f}", "Exposition": "{:.0f}", "Vulnérabilité": "{:.0f}",
                                   "Score": "{:.1f}"}),
                 hide_index=True, width="stretch")

# ----------------------------------------------------------------------------------------------
# 4. Fiche commune
# ----------------------------------------------------------------------------------------------
with tabs[3]:
    opts = d.sort_values("pop", ascending=False)
    lab = (opts["commune"] + " (" + opts["code_insee"] + ")").tolist()
    choix = st.selectbox("Rechercher une commune (nom ou code INSEE)", lab, index=0)
    r = opts.iloc[lab.index(choix)]
    st.markdown(f"### {r['commune']} <span style='color:{GREY};font-size:1rem'>· {r['code_insee']} · "
                f"dép. {r['dep_code']} · {r['region']}</span>", unsafe_allow_html=True)
    k2 = st.columns(5)
    kpi(k2[0], "Population", fmt(r["pop"]), f"densité {fmt(pick(df_all.loc[[r.name]], 'densite').iloc[0])} hab/km²")
    kpi(k2[1], "Score de priorité", fmt(r["score_priorite"], 1), r["statut"], warn=bool(r["prioritaire"]))
    kpi(k2[2], "Arrêtés CatNat", fmt(r["total_catnat"]), f"dont {fmt(r.get('catnat_10ans'))} sur 10 ans")
    kpi(k2[3], "Familles DDRM", fmt(r.get("ddrm_nb_familles")), "risques recensés")
    kpi(k2[4], "PPR opposables", fmt(r["ppr_total"]), "AZI ✔" if r.get("a_azi") else "pas d'AZI")
    st.write("")
    a, b = st.columns([1, 1])
    axes = {"CatNat 10 ans": "p_catnat", "Risques DDRM": "p_ddrm", "PPR": "p_ppr", "Densité": "p_dens",
            "Population âgée": "p_age", "Niveau de vie faible": "p_pauvre"}
    vals = [r[v] for v in axes.values()]
    ref_dep = [df_all[df_all["dep_code"] == r["dep_code"]][v].median() for v in axes.values()]
    rad = go.Figure()
    rad.add_trace(go.Scatterpolar(r=ref_dep + ref_dep[:1], theta=list(axes) + [list(axes)[0]], name="Médiane du département",
                                  line=dict(color=GREY, dash="dot"), fill="toself", fillcolor="rgba(138,148,166,.15)"))
    rad.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=list(axes) + [list(axes)[0]], name=r["commune"],
                                  line=dict(color=RED, width=3), fill="toself", fillcolor="rgba(231,111,81,.25)"))
    rad.update_layout(polar=dict(radialaxis=dict(range=[0, 100], gridcolor="#E3E8EF")),
                      title="Profil (rang percentile national, 0-100)")
    a.plotly_chart(style(rad, 420), width="stretch")
    if serie is not None:
        s = serie[serie["code_commune"] == r["code_insee"]].groupby(["annee", "type"], as_index=False)["nb"].sum()
        if s.empty:
            b.info("Aucun arrêté CatNat enregistré pour cette commune.")
        else:
            f6 = px.bar(s, x="annee", y="nb", color="type", color_discrete_map=TYPE_COLOR,
                        title="Arrêtés CatNat par année", labels={"annee": "Année", "nb": "Arrêtés", "type": ""})
            b.plotly_chart(style(f6, 420), width="stretch")
    else:
        types_c = pd.DataFrame({"Type": [TYPES[c][0] for c in TYPES if c in d], "Arrêtés": [r[c] for c in TYPES if c in d]})
        b.plotly_chart(style(px.bar(types_c, x="Type", y="Arrêtés", color="Type", color_discrete_map=TYPE_COLOR,
                                    title="Arrêtés CatNat par type"), 420, False), width="stretch")
    ddrm_cols = [c for c in df_all.columns if c.startswith("ddrm_") and c not in ("ddrm_nb_familles", "ddrm_recense")]
    presents = [c.replace("ddrm_", "").replace("_", " ") for c in ddrm_cols if r[c] and r[c] > 0]
    st.markdown("**Risques recensés au DDRM :** " + (", ".join(presents) if presents else "aucun recensé"))
    flags = [f for f in ("niveau_vie_manquant", "relief_impute", "pop_faible", "hors_recensement", "alt_incoherente")
             if f in r.index and bool(r[f])]
    if flags:
        st.markdown(f'<div class="note">⚠️ Qualité : {", ".join(flags)} (valeurs imputées ou fragiles pour cette commune).</div>',
                    unsafe_allow_html=True)

# ----------------------------------------------------------------------------------------------
# 5. Qualité
# ----------------------------------------------------------------------------------------------
with tabs[4]:
    q1, q2 = st.columns(2)
    flagcols = {"niveau_vie_manquant": "Niveau de vie imputé (médiane dép. → région → France)",
                "relief_impute": "Relief imputé", "pop_faible": "Population très faible",
                "hors_recensement": "Hors recensement", "alt_incoherente": "Altitude incohérente"}
    fl = pd.DataFrame([(v, int(df_all[k_].fillna(False).astype(bool).sum())) for k_, v in flagcols.items() if k_ in df_all],
                      columns=["Indicateur", "Communes"])
    f7 = px.bar(fl.sort_values("Communes"), x="Communes", y="Indicateur", orientation="h",
                color_discrete_sequence=[TEAL], title="Indicateurs de qualité (base complète)", text="Communes")
    q1.plotly_chart(style(f7, 380, False), width="stretch")
    mq = (df_all.isna().mean() * 100).sort_values(ascending=False)
    mq = mq[mq > 0].head(15).reset_index()
    mq.columns = ["Variable", "% manquant"]
    f8 = px.bar(mq.sort_values("% manquant"), x="% manquant", y="Variable", orientation="h",
                color_discrete_sequence=[AMBER], title="Variables comportant le plus de valeurs manquantes")
    q2.plotly_chart(style(f8, 380, False), width="stretch")
    st.markdown("##### Variables avant / après winsorisation")
    w_cols = sorted({c[:-2] for c in df_all.columns if c.endswith("_w") and c[:-2] in df_all.columns})
    if w_cols:
        v = st.selectbox("Variable", w_cols)
        fa, fb = st.columns(2)
        fa.plotly_chart(style(px.histogram(df_all, x=v, nbins=60, title=f"{v} (brute)",
                                           color_discrete_sequence=[GREY]), 330, False), width="stretch")
        fb.plotly_chart(style(px.histogram(df_all, x=v + "_w", nbins=60, title=f"{v}_w (winsorisée 1 %-99 %)",
                                           color_discrete_sequence=[TEAL]), 330, False), width="stretch")
    st.download_button("⬇️ Télécharger la sélection (CSV)", d.drop(columns=["metropole"]).to_csv(index=False).encode("utf-8"),
                       "selection_communes.csv", "text/csv")

# ----------------------------------------------------------------------------------------------
# 6. Méthode
# ----------------------------------------------------------------------------------------------
with tabs[5]:
    st.markdown(f"""
#### Comment lire cette application
- **Arrêtés CatNat** : un arrêté de catastrophe naturelle par commune, risque et période. Cet historique mesure
  la **fréquence des événements reconnus**, pas une probabilité. Les tempêtes nationales de 1982, 1983 et 1999
  peuvent être exclues des séries.
- **Exposition (0-100)** : moyenne pondérée des rangs percentiles de trois indicateurs : arrêtés des 10 dernières années,
  nombre de familles de risques recensées au DDRM, nombre de PPR opposables.
- **Vulnérabilité (0-100)** : moyenne pondérée des rangs percentiles de la part des 75 ans et plus (35 %),
  du niveau de vie médian inversé (30 %) et de la densité (35 %).
- **Score de priorité** = {alpha:.2f} × exposition + {1 - alpha:.2f} × vulnérabilité. Les poids se règlent dans la barre
  latérale. Une commune est « prioritaire » si son score figure parmi les {seuil} % les plus élevés de métropole.
- **Données manquantes** : seules deux variables sont imputées (niveau de vie médian et relief, par la médiane du département,
  puis de la région, puis de la France). Les communes concernées sont repérées par des indicateurs de qualité.
- **Valeurs extrêmes** : des copies winsorisées (`_w`, percentiles 1 % et 99 %) sont utilisées pour les scores ; les valeurs
  d'origine restent dans la base.

#### Limites
Le score est un outil de **tri et de comparaison**, pas une mesure du danger réel : il ne tient pas encore compte
du retrait-gonflement des argiles (RGA), des installations classées ni du zonage sismique, non intégrés à ce stade.
""")