"""Dashboard - Risco de crédito em financeira de varejo (Grupo 12, Streamlit)."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Risco de crédito", page_icon="💳", layout="wide")

# Paleta única: vermelho = inadimplência, azul = juros / volume, cinza = neutro
COR_RISCO = "#C0392B"
COR_JUROS = "#2E6F9E"
COR_NEUTRA = "#8A95A1"
ESCALA_RISCO = ["#FDEDEC", "#F5B7B1", "#E74C3C", "#922B21"]

ROTULOS = {
    "canal_originacao": "Canal de originação",
    "finalidade_credito": "Finalidade do crédito",
    "faixa_escolaridade": "Escolaridade",
}
ORDEM_ESC = ["fundamental", "medio", "superior", "pos"]
FAIXAS_SCORE = [-1, 400, 500, 600, 700, 800, 1000]
ROT_SCORE = ["0–400", "401–500", "501–600", "601–700", "701–800", "801–1000"]
FAIXAS_COMP = [-0.001, 0.10, 0.20, 0.30, 0.50, float("inf")]
ROT_COMP = ["até 10%", "10–20%", "20–30%", "30–50%", "50–90%"]


# ------------------------------------------------------------------ dados
@st.cache_data
def carregar() -> pd.DataFrame:
    df = pd.read_csv(Path(__file__).parent / "risco_credito.csv", parse_dates=["data_proposta"])
    df["mes"] = df["data_proposta"].dt.to_period("M").dt.to_timestamp()
    df["faixa_score"] = pd.cut(df["score_bureau"], FAIXAS_SCORE, labels=ROT_SCORE)
    df["faixa_comprometimento"] = pd.cut(df["comprometimento_renda"], FAIXAS_COMP, labels=ROT_COMP)
    df["situacao"] = df["mau_pagador_12m"].map({0: "Adimplente", 1: "Mau pagador"})
    return df


def agregar(d: pd.DataFrame, col: str) -> pd.DataFrame:
    g = d.groupby(col, observed=True)
    out = g.agg(
        propostas=("id_proposta", "count"),
        inadimplencia=("mau_pagador_12m", "mean"),
        valor_medio=("valor_solicitado", "mean"),
        juros_medio=("taxa_juros_am", "mean"),
        score_medio=("score_bureau", "mean"),
        renda_mediana=("renda_mensal", "median"),
        comprometimento=("comprometimento_renda", "mean"),
    ).reset_index()
    out["inadimplencia"] *= 100
    out["comprometimento"] *= 100
    return out


def estilo(fig, altura=380):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=50, b=10),
                      template="plotly_white", font=dict(size=13))
    return fig


df = carregar()

# ---------------------------------------------------------------- filtros
st.sidebar.header("Filtros")
d_min, d_max = df["data_proposta"].min().date(), df["data_proposta"].max().date()
periodo = st.sidebar.slider("Período da proposta", d_min, d_max, (d_min, d_max), format="DD/MM/YYYY")
score_rng = st.sidebar.slider("Score do bureau", 0, 1000, (0, 1000), step=10)
canais = st.sidebar.multiselect("Canal de originação", sorted(df["canal_originacao"].unique()),
                                default=sorted(df["canal_originacao"].unique()))
finalidades = st.sidebar.multiselect("Finalidade do crédito", sorted(df["finalidade_credito"].unique()),
                                     default=sorted(df["finalidade_credito"].unique()))
st.sidebar.caption("Os filtros valem para todos os gráficos, indicadores e para a tabela.")

f = df[
    df["data_proposta"].dt.date.between(*periodo)
    & df["score_bureau"].between(*score_rng)
    & df["canal_originacao"].isin(canais)
    & df["finalidade_credito"].isin(finalidades)
]

st.title("💳 Risco de crédito em financeira de varejo")
st.caption("Propostas de crédito pessoal aprovadas entre 2022 e 2024 (amostra de 50.000). "
           "**Mau pagador** = atraso acima de 90 dias nos 12 meses seguintes à proposta.")

if f.empty:
    st.warning("Nenhuma proposta com os filtros selecionados. Ajuste os filtros na barra lateral.")
    st.stop()

# ------------------------------------------------------------ big numbers
c1, c2, c3, c4 = st.columns(4)
c1.metric("Propostas aprovadas", f"{len(f):,}".replace(",", "."))
c2.metric("Taxa de inadimplência", f"{f['mau_pagador_12m'].mean() * 100:.1f}%".replace(".", ","),
          help="Percentual de propostas com atraso > 90 dias em 12 meses")
c3.metric("Taxa de juros média", f"{f['taxa_juros_am'].mean():.2f}".replace(".", ",") + "% a.m.")
c4.metric("Valor médio solicitado", f"R$ {f['valor_solicitado'].mean():,.0f}".replace(",", "."))

st.divider()

# ================================================== Pergunta 1 - tempo
st.header("1. Como a inadimplência e os juros variaram ao longo do tempo?")
mensal = f.groupby("mes").agg(inad=("mau_pagador_12m", "mean"), juros=("taxa_juros_am", "mean"),
                              n=("id_proposta", "count")).reset_index()
mensal["inad"] *= 100
fig = go.Figure()
fig.add_trace(go.Scatter(x=mensal["mes"], y=mensal["inad"], name="Inadimplência (%)",
                         mode="lines+markers", line=dict(color=COR_RISCO, width=3)))
fig.add_trace(go.Scatter(x=mensal["mes"], y=mensal["juros"], name="Taxa de juros média (% a.m.)",
                         mode="lines", line=dict(color=COR_JUROS, width=3, dash="dot"), yaxis="y2"))
fig.update_layout(
    title="Inadimplência e taxa de juros média por mês da proposta",
    xaxis_title="Mês da proposta",
    yaxis=dict(title="Inadimplência (%)", color=COR_RISCO),
    yaxis2=dict(title="Juros (% ao mês)", overlaying="y", side="right", color=COR_JUROS),
    legend=dict(orientation="h", y=-0.2),
)
st.plotly_chart(estilo(fig, 400), width="stretch")
st.caption("O mês refere-se à data da proposta; o desfecho (atraso) é observado nos 12 meses seguintes.")

st.divider()

# ================================================ Pergunta 2 - grupos
st.header("2. Quais grupos de clientes e de propostas diferem na inadimplência?")
agrupar = st.radio("Agrupar por", list(ROTULOS), format_func=ROTULOS.get, horizontal=True)
ag = agregar(f, agrupar)
if agrupar == "faixa_escolaridade":
    ag["faixa_escolaridade"] = pd.Categorical(ag["faixa_escolaridade"], ORDEM_ESC, ordered=True)
    ag = ag.sort_values("faixa_escolaridade")
else:
    ag = ag.sort_values("inadimplencia", ascending=False)

col_a, col_b = st.columns(2)
with col_a:
    fig = px.bar(ag, x=agrupar, y="inadimplencia", text=ag["inadimplencia"].round(1).astype(str) + "%",
                 color_discrete_sequence=[COR_RISCO],
                 labels={agrupar: ROTULOS[agrupar], "inadimplencia": "Inadimplência (%)"},
                 title=f"Inadimplência por {ROTULOS[agrupar].lower()}")
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, ag["inadimplencia"].max() * 1.2])
    st.plotly_chart(estilo(fig), width="stretch")
with col_b:
    uf = f.groupby("uf").agg(n=("id_proposta", "count"), inad=("mau_pagador_12m", "mean"),
                             renda=("renda_mensal", "median")).reset_index()
    uf = uf[uf["n"] >= 100]
    uf["inad"] *= 100
    fig = px.scatter(uf, x="renda", y="inad", size="n", text="uf", size_max=40,
                     color_discrete_sequence=[COR_NEUTRA],
                     labels={"renda": "Renda mensal mediana (R$)", "inad": "Inadimplência (%)",
                             "n": "Propostas"},
                     title="UFs: renda mediana × inadimplência (UFs com ≥ 100 propostas)")
    fig.update_traces(textposition="top center")
    st.plotly_chart(estilo(fig), width="stretch")

st.subheader("Estatísticas agregadas por categoria")
tab = ag.rename(columns={
    agrupar: ROTULOS[agrupar], "propostas": "Propostas", "inadimplencia": "Inadimplência (%)",
    "valor_medio": "Valor médio (R$)", "juros_medio": "Juros médio (% a.m.)",
    "score_medio": "Score médio", "renda_mediana": "Renda mediana (R$)",
    "comprometimento": "Comprometimento médio (%)"})
st.dataframe(
    tab.style.format({"Propostas": "{:,.0f}", "Inadimplência (%)": "{:.1f}", "Valor médio (R$)": "{:,.0f}",
                      "Juros médio (% a.m.)": "{:.2f}", "Score médio": "{:.0f}",
                      "Renda mediana (R$)": "{:,.0f}", "Comprometimento médio (%)": "{:.1f}"}),
    width="stretch", hide_index=True)

st.divider()

# ============================================ Pergunta 3 - relações
st.header("3. Como a inadimplência se relaciona com o score e o comprometimento de renda?")
col_c, col_d = st.columns(2)
with col_c:
    sc = agregar(f, "faixa_score")
    fig = px.bar(sc, x="faixa_score", y="inadimplencia", text=sc["inadimplencia"].round(1).astype(str) + "%",
                 color_discrete_sequence=[COR_RISCO],
                 labels={"faixa_score": "Faixa de score do bureau", "inadimplencia": "Inadimplência (%)"},
                 title="Inadimplência por faixa de score")
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, sc["inadimplencia"].max() * 1.2])
    st.plotly_chart(estilo(fig), width="stretch")
with col_d:
    piv = (f.pivot_table(index="faixa_score", columns="faixa_comprometimento",
                         values="mau_pagador_12m", aggfunc="mean", observed=True) * 100)
    fig = px.imshow(piv.round(1), text_auto=True, aspect="auto", color_continuous_scale=ESCALA_RISCO,
                    labels=dict(x="Comprometimento da renda (parcela/renda)", y="Faixa de score",
                                color="Inadimplência (%)"),
                    title="Inadimplência: score × comprometimento de renda")
    st.plotly_chart(estilo(fig), width="stretch")

col_e, col_f = st.columns(2)
with col_e:
    fig = px.box(f, x="situacao", y="comprometimento_renda", color="situacao",
                 category_orders={"situacao": ["Adimplente", "Mau pagador"]},
                 color_discrete_map={"Adimplente": COR_NEUTRA, "Mau pagador": COR_RISCO},
                 labels={"situacao": "Situação em 12 meses", "comprometimento_renda": "Parcela / renda"},
                 title="Comprometimento de renda: adimplentes × maus pagadores")
    fig.update_layout(showlegend=False)
    st.plotly_chart(estilo(fig), width="stretch")
with col_f:
    at = agregar(f.assign(atrasos=f["num_atrasos_24m"].clip(upper=4).map(
        lambda x: "4 ou mais" if x == 4 else str(x))), "atrasos")
    fig = px.bar(at, x="atrasos", y="inadimplencia", text=at["inadimplencia"].round(1).astype(str) + "%",
                 color_discrete_sequence=[COR_RISCO],
                 labels={"atrasos": "Atrasos nos últimos 24 meses", "inadimplencia": "Inadimplência (%)"},
                 title="Inadimplência por histórico de atrasos")
    fig.update_traces(textposition="outside")
    fig.update_yaxes(range=[0, at["inadimplencia"].max() * 1.2])
    st.plotly_chart(estilo(fig), width="stretch")

st.caption("Fonte: risco_credito.csv (dataset fornecido para o Projeto 2). Dashboard construído com Streamlit e Plotly.")
