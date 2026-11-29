import os, json, datetime as dt
from collections import Counter
from html import escape
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from electoral import PROVINCES, REGIONS, allocate, margins
from fuentes import LIVE, API, get, manifest, api_snapshot, public_snapshot, demo, norm
from participacion import public_turnout, api_turnout
from bloques import BLOCKS, RIGHT, LEFT, JUNTS, OTHER, COLORS, PARTY_COLORS, default_block, seat_radar, block_summary, relative_limit, margin_class

st.set_page_config(page_title='Radar 29N',page_icon='🗳️',layout='wide')
st.title('Radar 29N')
st.caption('Congreso · 350 diputados · mayoría absoluta: 176')
try: key=st.secrets.get('GENERALES29N_API_KEY',os.getenv('GENERALES29N_API_KEY',''))
except Exception: key=os.getenv('GENERALES29N_API_KEY','')
mode=st.sidebar.radio('Fuente de datos',['Directo · 29N Responde (sin clave)','Directo · Generales29N (API)','Histórico 2023 · Generales29N','Demostración ficticia','Importar JSON'])
refresh=st.sidebar.checkbox('Actualizar automáticamente cada 15 segundos',value=True)
region=st.sidebar.selectbox('Comunidad autónoma',['Todas']+list(REGIONS))
allowed=list(PROVINCES) if region=='Todas' else REGIONS[region]
prov=st.sidebar.selectbox('Circunscripción',['Todas']+[PROVINCES[c][0] for c in allowed])
relative_pct=st.sidebar.slider('Margen máximo (% de votos válidos provinciales)',0.1,10.0,2.0,0.1,format='%.1f %%')
st.sidebar.caption('Muy ajustada: hasta 0,5%; alta: hasta 1%; moderada: hasta 2%. Se usa el total válido contabilizado en cada provincia.')
minimum_pct=st.sidebar.slider('Escrutinio provincial mínimo para clasificar escaños (%)',0,100,40,5,key='minimum_pct_v40')
upload=st.sidebar.file_uploader('JSON normalizado',type='json') if mode=='Importar JSON' else None
st.sidebar.caption('Los filtros geográficos de esta barra afectan a la participación. El explorador provincial tiene sus propios filtros. No modifican el total nacional. Ningún dato es una predicción electoral.')
if st.sidebar.button('Actualizar ahora'): st.cache_data.clear(); st.rerun()

@st.cache_data(ttl=15,show_spinner=False)
def public_data(): return get(LIVE)
@st.cache_data(ttl=300,max_entries=12,show_spinner=False)
def get_turnout(meta,key): return api_turnout(meta,key)
@st.cache_data(ttl=30,show_spinner=False)
def get_manifest(key): return manifest(key)
@st.cache_data(ttl=300,max_entries=12,show_spinner=False)
def get_api(base,key,historical=False): return api_snapshot(base,key,historical)
@st.cache_data(show_spinner=False,max_entries=12)
def compute(provinces):
    details=[]; changes=[]; totals=Counter(); votes=Counter(); warnings=[]
    for p in provinces:
        code=p['code']; name=PROVINCES[code][0]; n=p['seats']; a,w,tie=allocate(p['votes'],n,p['blank'])
        reported={k:v for k,v in p['official'].items() if v}
        if tie: warnings.append(f'{name}: empate exacto; el cálculo no resuelve el sorteo oficial.')
        if reported and reported!=a: warnings.append(f'{name}: el reparto comunicado por la fuente difiere del cálculo; se usa el comunicado si está completo, y no se calcula el margen.')
        complete_report=sum(reported.values())==n
        shown=reported if complete_report else a
        totals.update(shown); votes.update(p['votes'])
        for k,v in p['votes'].items():
            details.append({'Provincia':name,'Código':code,'Partido':k,'Votos':v,'% válidos':round(100*v/p['valid'],2),'Escaños':shown.get(k,0),'Escrutado %':p['pct']})
        if not tie and not (reported and reported!=a):
            for r in margins(p['votes'],n,p['blank']):
                changes.append({'Provincia':name,'Código':code,'Aspira':r['aspira'],'Defiende':r['defiende'],'Votos adicionales':r['votos'],'Escaños actuales':r['actual'],'Escaños si gana':r['nuevo'],'Escrutado %':p['pct'],'% sobre válidos actuales':100*r['votos']/p['valid'],'Votos válidos':p['valid'],'Intensidad':margin_class(r['votos'],p['valid'])})
    return dict(totals),dict(votes),details,changes,warnings

def number(n): return f'{n:,}'.replace(',','.')

@st.cache_data(show_spinner=False,max_entries=24)
def cached_radar(provinces,groups,relative_pct,minimum_pct):
    return seat_radar(provinces,groups,minimum_pct=minimum_pct,relative_pct=relative_pct)

def render_dispute_cards(cards,color):
    """Responsive cards: one seat in the main radar, one scenario in the explorer."""
    def dot(p):
        c=color.get(p,PARTY_COLORS.get(norm(p),COLORS[default_block(p,mode=='Demostración ficticia')]))
        return f'<span aria-hidden="true" style="display:inline-block;width:10px;height:10px;border-radius:3px;background:{c};margin-right:5px"></span>'
    def pct_text(v,decimals=2):
        return '—' if pd.isna(v) else f'{float(v):.{decimals}f}'.replace('.',',')+' %'
    parts=[]
    for x in cards:
        severity=x['severity']
        accent={'Muy ajustada':'#C2410C','Alta':'#B7791F','Moderada':'#64748B','Amplia':'#64748B'}.get(severity,'#64748B')
        contenders=[]
        for p,v,relative in x['challengers']:
            contenders.append(
                '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 12px;padding:8px 0;border-top:1px solid rgba(128,128,128,.22)">'
                f'<span style="min-width:0;flex:1 1 105px;overflow-wrap:anywhere">{dot(p)}<strong>{escape(str(p))}</strong></span>'
                f'<span style="text-align:right;font-variant-numeric:tabular-nums"><strong style="font-size:1.13rem">+{number(int(v))}</strong> votos'
                f'<span style="display:block;font-size:.75rem;opacity:.78">{pct_text(relative,3)} de válidos</span></span></div>')
        progress=0 if pd.isna(x['pct']) else max(0,min(100,float(x['pct'])))
        incumbent=x['incumbent']
        ordinal=f" · {int(x['ordinal'])}º escaño" if x.get('ordinal') is not None else ''
        parts.append(
            f'<article aria-label="Disputa en {escape(str(x["province"]),quote=True)}" style="box-sizing:border-box;min-width:0;max-width:100%;border:1px solid rgba(128,128,128,.3);border-left:4px solid {accent};border-radius:10px;padding:12px;overflow-wrap:anywhere">'
            '<div style="display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:3px 8px">'
            f'<strong style="font-size:1.02rem">{escape(str(x["province"]))}</strong><span style="font-size:.77rem;opacity:.85">{escape(str(severity))}</span></div>'
            f'<div style="font-size:.76rem;opacity:.78;margin:4px 0">{pct_text(x["pct"])} escrutado{ordinal}</div>'
            f'<div aria-hidden="true" style="height:4px;background:rgba(128,128,128,.18);border-radius:4px;margin:5px 0 11px"><div style="height:4px;width:{progress:.2f}%;background:#748da8;border-radius:4px"></div></div>'
            f'<div style="font-size:.8rem;opacity:.8">Defiende</div><div style="margin:3px 0 10px">{dot(incumbent)}<strong>{escape(str(incumbent))}</strong></div>'
            '<div style="font-size:.8rem;opacity:.8">Aspira · votos adicionales</div>'
            +''.join(contenders)+'</article>')
    if parts:
        st.markdown('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:10px;width:100%;max-width:100%;box-sizing:border-box">'+''.join(parts)+'</div>',unsafe_allow_html=True)

def render_unrepresented_votes(details):
    """Votes cast for lists with zero seats in the same constituency."""
    totals=Counter()
    lost=Counter()
    by_party={b:Counter() for b in BLOCKS}
    for row in details[['Partido','Votos','Escaños']].itertuples(index=False,name=None):
        party,votes,seats=row
        b=default_block(party,mode=='Demostración ficticia')
        totals[b]+=int(votes)
        if int(seats)==0:
            lost[b]+=int(votes)
            by_party[b][party]+=int(votes)
    st.subheader('Votos sin escaño por bloque')
    st.caption('Votos a candidaturas que no obtienen ningún diputado en su circunscripción, aunque sí tengan representación en otras. Recuento provisional.')
    labels={RIGHT:'Derecha',LEFT:'Izquierda y nacionalistas',JUNTS:'Junts',OTHER:'Otros'}
    cards=[]
    for b in (RIGHT,LEFT):
        share=100*lost[b]/totals[b] if totals[b] else 0
        pct=f'{share:.2f}'.replace('.',',')
        cards.append(
            f'<div style="min-width:0;box-sizing:border-box;border:1px solid rgba(128,128,128,.25);border-left:4px solid {COLORS[b]};border-radius:9px;padding:12px;overflow-wrap:anywhere">'
            f'<div style="font-size:.87rem;font-weight:650">{escape(labels[b])}</div>'
            f'<div style="font-size:clamp(1.35rem,5vw,2rem);font-weight:750;color:{COLORS[b]};font-variant-numeric:tabular-nums">{number(lost[b])}</div>'
            f'<div style="font-size:.78rem">votos sin escaño · <strong>{pct} %</strong> de los votos del bloque</div>'
            f'<div style="height:5px;border-radius:4px;background:rgba(128,128,128,.18);margin-top:8px"><div style="height:5px;width:{share:.2f}%;border-radius:4px;background:{COLORS[b]}"></div></div></div>')
    st.markdown('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:10px;width:100%;max-width:100%">'+''.join(cards)+'</div>',unsafe_allow_html=True)
    st.caption(f'Total derecha + izquierda y nacionalistas: {number(lost[RIGHT]+lost[LEFT])} · Junts: {number(lost[JUNTS])} · Otros: {number(lost[OTHER])}.')
    with st.expander('Desglose de votos sin escaño por candidatura'):
        for b in BLOCKS:
            st.markdown(f'**{labels[b]} · {number(lost[b])} votos**')
            if not lost[b]:
                st.caption('Sin votos de este tipo en los datos recibidos.')
                continue
            rows=[]
            for party,n in by_party[b].most_common():
                if n:
                    rows.append(f'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;padding:6px 0;border-bottom:1px solid rgba(128,128,128,.18)"><span style="min-width:0;overflow-wrap:anywhere">{escape(str(party))}</span><strong>{number(n)}</strong></div>')
            st.markdown(''.join(rows),unsafe_allow_html=True)
    st.caption('No incluye votos blancos, nulos ni restos de candidaturas que sí obtienen escaños. Solo se contabilizan las circunscripciones recibidas; no se aplica el mínimo del 40 % reservado al radar de disputas.')

def render_majorities(provinces,color,live,details=None):
    names=sorted({k for p in provinces for k in p['votes']})
    # Recompute the explicit grouping on each refresh, including newly reported parties.
    dashboard=st.container()
    groups={p:default_block(p,mode=='Demostración ficticia') for p in names}
    with st.expander('Composición de los bloques políticos'):
        st.markdown('**Derecha:** PP, Vox y UPN. **Izquierda y nacionalistas:** PSOE, Frente Amplio (y sus confluencias), Podemos, Sumar, ERC, EH Bildu, PNV, BNG y CC. **Junts:** separado. El resto de candidaturas no se suma a ninguno de los dos bloques.')
        st.caption('Criterio analítico basado en los apoyos de la [investidura del 16/11/2023](https://www.congreso.es/es/notas-de-prensa?_notasprensa_mvcPath=detalle&_notasprensa_notaId=45970), adaptado a las candidaturas del 29N. No presupone futuros pactos.')
        if names:
            for b in BLOCKS:
                assigned=[p for p in names if groups[p]==b]
                if assigned: st.caption(b+': '+', '.join(assigned))
    with dashboard:
        r=cached_radar(provinces,groups,relative_pct,minimum_pct)
        summary=block_summary(r,groups)
        st.markdown('**Reparto provisional del escrutinio**')
        actual_fig=go.Figure()
        current_order=sorted(r['current'],key=lambda p:(BLOCKS.index(groups.get(p,OTHER)),-r['current'][p],p))
        for block in (RIGHT,JUNTS,LEFT,OTHER):
            for p in current_order:
                n=r['current'][p]
                if n and groups.get(p,OTHER)==block:
                    actual_fig.add_trace(go.Bar(name=p,x=[n],y=['Congreso'],orientation='h',marker_color=color.get(p,PARTY_COLORS.get(norm(p),COLORS[block])),text=[str(n) if n>=8 else ''],textposition='inside',hovertemplate=p+': %{x} escaños provisionales<extra></extra>'))
            if block==RIGHT:
                remaining=max(0,350-sum(r['current'].values()))
                if remaining: actual_fig.add_trace(go.Bar(name='Sin asignar',x=[remaining],y=['Congreso'],orientation='h',marker_color='#E8EAED',hovertemplate='Sin asignar: %{x}<extra></extra>'))
        actual_fig.update_layout(barmode='stack',height=100,margin=dict(l=5,r=5,t=28,b=24),xaxis=dict(range=[0,350],tickvals=[0,176,350],fixedrange=True),yaxis=dict(visible=False,fixedrange=True),showlegend=False)
        actual_fig.add_vline(x=176,line_dash='dot',annotation_text='Mayoría 176',annotation_position='top')
        st.plotly_chart(actual_fig,use_container_width=True,config={'displayModeBar':False},key='actual_bar_'+mode)
        st.caption(' · '.join(f'{p}: {r["current"][p]}' for p in current_order if r['current'][p]) or 'A la espera del primer reparto.')
        st.markdown('**Consolidación y escaños en disputa**')
        st.caption(f'Margen: {relative_pct:g}% de votos válidos · escrutinio mínimo: {minimum_pct}%')
        fig=go.Figure()
        legend_items=[]
        ordered=sorted(r['fixed'],key=lambda p:(BLOCKS.index(groups.get(p,OTHER)), -r['fixed'][p],p))
        def segment(label,n,c,caption):
            if not n: return
            legend_items.append((label,n,c))
            fig.add_trace(go.Bar(name=label,x=[n],y=['Congreso'],orientation='h',marker_color=c,text=[str(n) if n>=8 else ''],textposition='inside',insidetextanchor='middle',hovertemplate=caption+': %{x} escaños<extra></extra>'))
        for b in (RIGHT,):
            for p in ordered:
                if groups.get(p,OTHER)==b: segment(p,r['fixed'][p],color.get(p,PARTY_COLORS.get(norm(p),COLORS[b])),p+' · consolidado según criterio')
        segment('En disputa',len(r['disputes']),'#9299A3','En disputa por margen')
        segment('Sin clasificar',r['unknown'],'#D1D5DB','Sin clasificar: escrutinio insuficiente o reparto no verificable')
        segment('Sin datos',r['missing'],'#E8EAED','Sin datos provinciales')
        for b in (JUNTS,LEFT,OTHER):
            for p in ordered:
                if groups.get(p,OTHER)==b: segment(p,r['fixed'][p],color.get(p,PARTY_COLORS.get(norm(p),COLORS[b])),p+' · consolidado según criterio')
        fig.update_layout(barmode='stack',height=110,margin=dict(l=5,r=5,t=28,b=24),xaxis=dict(range=[0,350],tickvals=[0,176,350],fixedrange=True),yaxis=dict(visible=False,fixedrange=True),showlegend=False,uniformtext_minsize=9,uniformtext_mode='hide')
        fig.add_vline(x=176,line_dash='dot',annotation_text='Mayoría 176',annotation_position='top')
        st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        legend=''.join(
            f'<span style="display:inline-flex;align-items:center;gap:4px;white-space:normal"><span aria-hidden="true" style="display:inline-block;width:10px;height:10px;flex-shrink:0;border:1px solid #888;border-radius:2px;background:{c}"></span>{escape(label)} <strong>{n}</strong></span>'
            for label,n,c in legend_items)
        st.markdown('<div aria-label="Leyenda de escaños" style="display:flex;flex-wrap:wrap;gap:4px 12px;font-size:0.78rem;margin-bottom:0.5rem">'+legend+'</div>',unsafe_allow_html=True)
        short_labels={RIGHT:'PP + Vox + UPN',LEFT:'PSOE + izquierda + nacionalistas (sin Junts)',JUNTS:'Junts'}
        for b in (RIGHT,LEFT,JUNTS):
            x=summary[b]
            c=COLORS[b]
            needed=f'<span><strong>{max(0,176-x["current"])}</strong> para 176 (reparto actual)</span>' if b!=JUNTS else ''
            st.markdown(
                f'<div style="border-left:4px solid {c};padding:0.35rem 0 0.35rem 0.65rem">'
                f'<div style="font-size:0.95rem;font-weight:650">{escape(short_labels[b])}</div>'
                f'<div style="display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 14px;font-size:0.8rem">'
                f'<span><strong style="font-size:1.8rem;color:{c}">{x["current"]}</strong> actuales</span>'
                f'<span><strong>{x["fixed"]}</strong> consolidados</span>'
                f'<span><strong style="font-size:1.35rem;color:{c}">{x["in_play"]}</strong> en juego</span>{needed}</div>'
                f'<div style="font-size:0.78rem;opacity:0.82">Puede ganar {x["gain"]} / perder {x["loss"]} frente a otro bloque</div></div>',
                unsafe_allow_html=True)
        st.markdown(f"**{len(r['disputes'])}** en disputa · **{r['unknown']+r['missing']}** sin evaluar · **{sum(x['severity']=='Muy ajustada' for x in r['disputes'])}** muy ajustados (≤ 0,5%)")
        other=summary[OTHER]
        relevant_others={p for p,n in r['current'].items() if n and groups.get(p,OTHER)==OTHER}
        for dispute in r['disputes']:
            relevant_others.update(p for p in dispute['challengers'] if groups.get(p,OTHER)==OTHER)
        if relevant_others:
            st.markdown(f"**Otros partidos · {other['current']} actuales · {other['fixed']} consolidados · {other['in_play']} en juego**")
            for p in sorted(relevant_others,key=lambda p:(-r['current'].get(p,0),p)):
                gains=sum(p in x['challengers'] for x in r['disputes'])
                st.caption(f"{p}: {r['current'].get(p,0)} actuales · {r['fixed'].get(p,0)} consolidados · {gains} plazas a las que aspira")
        st.caption('Consolidados según el margen y el mínimo de escrutinio seleccionado, no definitivos. Con escrutinio bajo pueden cambiar sustancialmente. Los escaños en juego de los bloques pueden solaparse.')
        with st.expander('Cómo interpretar los márgenes'):
            st.markdown('Gris oscuro: escaños sensibles al margen; gris claro: sin clasificación fiable. Cada escenario añade votos a una sola candidatura por provincia; no es una predicción ni una estimación de votos pendientes. Incluso al 100%, el margen mide sensibilidad matemática. Los bloques son agrupaciones analíticas, no pactos.')
        if details is not None and not details.empty:
            render_unrepresented_votes(details)
        st.subheader('¿Dónde están los escaños en juego?')
        focus=st.selectbox('Bloque afectado', ['Todos los bloques']+list(BLOCKS),key='majority_filter_'+mode)
        with st.expander('Filtros de las disputas'):
            dispute_region=st.selectbox('Comunidad autónoma',['Todas']+sorted(REGIONS),key='dispute_region_'+mode)
            dispute_codes=list(PROVINCES) if dispute_region=='Todas' else REGIONS[dispute_region]
            dispute_prov=st.selectbox('Circunscripción',['Todas']+sorted(dispute_codes,key=lambda k:PROVINCES[k][0]),format_func=lambda k:k if k=='Todas' else PROVINCES[k][0],key='dispute_prov_'+mode+'_'+dispute_region)
            intensity=st.selectbox('Intensidad',['Todas','Muy ajustada','Alta','Moderada','Amplia'],key='dispute_intensity_'+mode)
            order=st.selectbox('Ordenar por',['Menor margen relativo','Menos votos adicionales','Mayor escrutinio','Provincia'],key='dispute_sort_'+mode)
            limit=st.selectbox('Tarjetas visibles',[15,30,60,'Todas'],key='dispute_limit_'+mode)
        valid_by_code={p['code']:p['valid'] for p in provinces}
        selected=[]
        for x in r['disputes']:
            if x['code'] not in dispute_codes or (dispute_prov!='Todas' and x['code']!=dispute_prov): continue
            challengers=sorted(x['challengers'].items(),key=lambda kv:(kv[1],kv[0]))
            if focus!='Todos los bloques':
                challengers=[(p,v) for p,v in challengers if groups.get(p,OTHER)!=x['holder'] and (groups.get(p,OTHER)==focus or x['holder']==focus)]
            if not challengers: continue
            valid=valid_by_code[x['code']]
            min_votes=min(v for p,v in challengers)
            severity=margin_class(min_votes,valid)
            if intensity!='Todas' and severity!=intensity: continue
            selected.append({**x,'challengers':[(p,v,100*v/valid) for p,v in challengers],
                'targets':{groups.get(p,OTHER) for p,v in challengers},
                'min_votes':min_votes,'relative_pct':100*min_votes/valid,'severity':severity})
        sort_keys={'Menor margen relativo':lambda x:(x['relative_pct'],x['code']),
                   'Menos votos adicionales':lambda x:(x['min_votes'],x['code']),
                   'Mayor escrutinio':lambda x:(-x['pct'],x['relative_pct']),
                   'Provincia':lambda x:(x['province'],x['relative_pct'])}
        selected.sort(key=sort_keys[order])
        if selected:
            st.markdown(f"**{len(selected)} escaños en disputa** · {sum(x['severity']=='Muy ajustada' for x in selected)} muy ajustados")
            visible=selected if limit=='Todas' else selected[:limit]
            render_dispute_cards(visible,color)
            st.caption(f'Mostrando {len(visible)} de {len(selected)} escaños. Cada tarjeta representa un escaño; puede tener varios aspirantes. Los votos adicionales mantienen fijas las demás candidaturas.')
            rows=[{'Provincia':x['province'],'Escaño actual':f"{x['incumbent']} ({x['ordinal']}º)",'Bloque defensor':x['holder'],'Aspirantes y votos adicionales':' · '.join(f'{p}: {number(v)}' for p,v,_ in x['challengers']),'Bloques aspirantes':' / '.join(sorted(x['targets'])),'Menor margen':x['min_votes'],'Margen %':round(x['relative_pct'],3),'Intensidad':x['severity'],'Umbral (votos)':x['limit'],'Escrutado %':x['pct'],'Estado del recuento':'100% comunicado; no proclamado' if x['pct']==100 else 'En curso'} for x in selected]
            table=pd.DataFrame(rows)
            with st.expander('Ver tabla completa (opcional)'):
                st.dataframe(table,hide_index=True,use_container_width=True)
            st.download_button('Descargar escaños en juego CSV',table.to_csv(index=False).encode('utf-8-sig'),'escanos-en-juego.csv','text/csv')
        else: st.info('No hay escaños en disputa para esta selección y criterio. El reparto provisional se muestra aunque no se alcance el mínimo provincial.')
        if r['coverage']:
            with st.expander('Circunscripciones todavía sin clasificar'):
                st.dataframe(pd.DataFrame([{'Provincia':PROVINCES[c][0],'Motivo':reason,'Escaños':n} for c,reason,n in r['coverage']]),hide_index=True,use_container_width=True)


# Published national advances, entered manually from Interior figures
# reproduced by RTVE, 29 November 2026, 18:18 CET. Not a live feed.
INTERIOR_ADVANCES=(
    {'scope':'00','hour':'14:00','pct':45.74,'ref':40.48,'manual':True},
    {'scope':'00','hour':'18:00','pct':68.16,'ref':53.13,'manual':True},
)

def render_turnout(rows,live):
    if live:
        present={(x['scope'],x['hour']) for x in rows}
        historical={(x['scope'],x['hour']):x['ref'] for x in INTERIOR_ADVANCES}
        rows=[dict(x,ref=historical[(x['scope'],x['hour'])],manual_ref=True) if x['ref'] is None and (x['scope'],x['hour']) in historical else x for x in rows]
        rows=[*rows,*[dict(x) for x in INTERIOR_ADVANCES if (x['scope'],x['hour']) not in present]]
    st.subheader('Participación')
    national=[x for x in rows if x['scope']=='00']
    if national:
        for advance in sorted(national,key=lambda x:x['hour']):
            current=f"{advance['pct']:.2f}".replace('.',',')
            old=advance['ref']
            comparison=''
            if old is not None:
                previous=f"{old:.2f}".replace('.',',')
                delta=f"{advance['pct']-old:+.2f}".replace('.',',')
                comparison=f" · 2023: {previous} % ({delta} pp)"
            st.markdown(f"**{advance['hour']} · {current} %**{comparison}")
        if any(x.get('manual') for x in national):
            st.caption('Fuente: Ministerio del Interior, datos difundidos por [RTVE (18:18, 29/11/2026)](https://www.rtve.es/noticias/20261129/elecciones-2026-datos-participacion/17321123.shtml). Avances nacionales incorporados manualmente mientras no los facilite el proveedor. Datos provisionales.')
        if any(x.get('manual_ref') for x in national):
            st.caption('Avances 2026: fuente automática del modo seleccionado (Ministerio del Interior). Referencia 2023: cifras incorporadas manualmente a partir de RTVE. Datos provisionales.')
    elif live:
        st.caption('A la espera del avance nacional de participación (14:00 y 18:00).')
    if rows:
        def make_table(items):
            return pd.DataFrame([{'Provincia':PROVINCES[x['scope']][0] if x['scope']!='00' else 'España','Avance':x['hour'],'2026 (%)':x['pct'],'2023 (%)':x['ref'],'Diferencia (pp)':round(x['pct']-x['ref'],2) if x['ref'] is not None else None} for x in items])
        with st.expander('Avances y comparación por provincia'):
            if national: st.dataframe(make_table(sorted(national,key=lambda x:x['hour'])),hide_index=True,use_container_width=True)
            codes=allowed if prov=='Todas' else [k for k in allowed if PROVINCES[k][0]==prov]
            local=[x for x in rows if x['scope'] in codes]
            if local:
                hours=sorted({x['hour'] for x in local})
                hour=st.selectbox('Avance provincial',hours,index=len(hours)-1,key='turnout_hour_'+mode)
                table=make_table(sorted([x for x in local if x['hour']==hour],key=lambda x:PROVINCES[x['scope']][0]))
                st.dataframe(table,hide_index=True,use_container_width=True)
                st.download_button('Descargar participación CSV',table.to_csv(index=False).encode('utf-8-sig'),'participacion.csv','text/csv')
            else: st.caption('Sin datos provinciales para la selección.')
    st.caption('Avances de participación, no porcentaje de escrutinio. Las diferencias se expresan en puntos porcentuales.')

def render_provincial(provinces,d,c,color):
    st.subheader('Explorador provincial')
    st.caption('Consulta el reparto actual y los márgenes de cada circunscripción sin cambiar el total nacional.')
    selected_region=st.selectbox('Comunidad autónoma',['Toda España']+sorted(REGIONS),key='explorer_region_'+mode)
    region_codes=list(PROVINCES) if selected_region=='Toda España' else REGIONS[selected_region]
    region_codes=sorted(region_codes,key=lambda k:PROVINCES[k][0])
    selected_code=st.selectbox('Provincia / circunscripción',['Todas']+region_codes,format_func=lambda k:k if k=='Todas' else PROVINCES[k][0],key='explorer_province_'+mode+'_'+selected_region)
    codes=region_codes if selected_code=='Todas' else [selected_code]
    filt=d[d['Código'].isin(codes)].copy()
    snapshots={p['code']:p for p in provinces}
    def party_color(p):
        return color.get(p,PARTY_COLORS.get(norm(p),COLORS[default_block(p,mode=='Demostración ficticia')]))
    def fmt_pct(v,decimals=2):
        return '—' if pd.isna(v) else f'{float(v):.{decimals}f}'.replace('.',',')+' %'
    def chip(p,n):
        return (f'<span style="display:inline-flex;align-items:center;gap:4px;padding:2px 6px;'
                f'border:1px solid rgba(128,128,128,.3);border-radius:5px;margin:2px;font-size:.78rem">'
                f'<span style="width:8px;height:8px;background:{party_color(p)};border-radius:2px"></span>'
                f'{escape(str(p))} <strong>{int(n)}</strong></span>')
    def html_table(headers,rows,widths):
        head=''.join(f'<th scope="col" style="width:{w};padding:8px 4px;text-align:{align};font-size:.76rem;opacity:.8;border-bottom:1px solid rgba(128,128,128,.45)">{escape(h)}</th>' for h,w,align in zip(headers,widths,['left']+['right']*(len(headers)-1)))
        body=''.join('<tr>'+''.join(f'<td style="padding:9px 4px;vertical-align:middle;overflow-wrap:anywhere;border-bottom:1px solid rgba(128,128,128,.18);text-align:{align};font-variant-numeric:tabular-nums">{cell}</td>' for cell,align in zip(row,['left']+['right']*(len(headers)-1)))+'</tr>' for row in rows)
        st.markdown('<table style="width:100%;table-layout:fixed;border-collapse:collapse;font-size:.85rem"><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table>',unsafe_allow_html=True)
    results_tab,margins_tab=st.tabs(['Resultados','Márgenes de escaño'])
    with results_tab:
        if selected_code=='Todas':
            sort_by=st.selectbox('Ordenar circunscripciones',['Nombre','Mayor escrutinio','Menor escrutinio','Más escaños'],key='explorer_order_'+mode)
            ordered=list(codes)
            if sort_by=='Mayor escrutinio': ordered.sort(key=lambda k:-(snapshots.get(k,{}).get('pct') or 0))
            elif sort_by=='Menor escrutinio': ordered.sort(key=lambda k:snapshots.get(k,{}).get('pct') or 0)
            elif sort_by=='Más escaños': ordered.sort(key=lambda k:-PROVINCES[k][1])
            rows=[]
            for k in ordered:
                p=snapshots.get(k)
                name=escape(PROVINCES[k][0])
                if p is None:
                    rows.append((f'<strong>{name}</strong>', '—','<span style="opacity:.65">Sin datos</span>'))
                    continue
                local=filt[(filt['Código']==k)&(filt['Escaños']>0)].sort_values(['Escaños','Votos'],ascending=False)
                seats=''.join(chip(row['Partido'],row['Escaños']) for _,row in local.iterrows())
                progress=max(0,min(100,float(p['pct'] or 0)))
                rows.append((f'<strong>{name}</strong><div style="font-size:.72rem;opacity:.7">{p["seats"]} escaños</div>',
                    f'<strong>{fmt_pct(p["pct"])}</strong><div style="background:rgba(128,128,128,.18);height:4px;border-radius:4px;margin-top:5px"><div style="height:4px;width:{progress:.2f}%;background:#748da8;border-radius:4px"></div></div>',
                    seats or '—'))
            html_table(['Provincia','Escrutado','Reparto provisional'],rows,['28%','23%','49%'])
            st.caption('Selecciona una provincia arriba para ver votos, porcentajes y escaños por candidatura.')
        elif filt.empty:
            st.info('Aún no hay resultados para esta circunscripción.')
        else:
            p=snapshots[selected_code]
            st.markdown(f'**{PROVINCES[selected_code][0]}** · {fmt_pct(p["pct"])} escrutado · {p["seats"]} escaños · {number(p["valid"])} votos válidos')
            only_seats=st.checkbox('Solo candidaturas con escaños',value=False,key='explorer_only_seats_'+mode)
            local=filt.sort_values('Votos',ascending=False)
            if only_seats: local=local[local['Escaños']>0]
            rows=[]
            for _,row in local.iterrows():
                party=row['Partido']; share=float(row['% válidos']); seats=int(row['Escaños'])
                label=f'<span style="display:inline-block;width:8px;height:8px;background:{party_color(party)};border-radius:2px;margin-right:5px"></span><strong>{escape(str(party))}</strong>'
                bar=f'<strong>{fmt_pct(share)}</strong><div style="height:4px;background:rgba(128,128,128,.15);border-radius:3px;margin-top:5px"><div style="height:4px;background:{party_color(party)};width:{max(0,min(100,share)):.2f}%;border-radius:3px"></div></div>'
                rows.append((label,number(int(row['Votos'])),bar,f'<strong>{seats}</strong>' if seats else '—'))
            html_table(['Partido','Votos','% válidos','Esc.'],rows,['34%','24%','26%','16%'])
            st.caption('Reparto provisional. El porcentaje se calcula sobre los votos válidos, incluidos los blancos.')
        if not filt.empty:
            st.download_button('Descargar resultados de la selección (CSV)',filt.drop(columns='Código').to_csv(index=False).encode('utf-8-sig'),'resultados-seleccion.csv','text/csv',key='explorer_results_csv_'+mode)
    with margins_tab:
        st.caption('Votos adicionales mínimos para ganar otro escaño, manteniendo fijas las demás candidaturas y los votos en blanco. No es una probabilidad.')
        if c.empty:
            st.info('No hay márgenes calculables en esta publicación.')
        else:
            local=c[c['Código'].isin(codes)].copy()
            parties=sorted(set(local['Aspira'])|set(local['Defiende']))
            chosen=st.selectbox('Candidatura',['Todas']+parties,key='explorer_margin_party_'+mode)
            if chosen!='Todas': local=local[(local['Aspira']==chosen)|(local['Defiende']==chosen)]
            scope=st.radio('Mostrar',['En disputa según el criterio','Todos los márgenes calculables'],horizontal=True,key='explorer_margin_scope_'+mode)
            if scope=='En disputa según el criterio':
                local=local[(local['Votos adicionales']<=local['Votos válidos'].map(lambda v:relative_limit(int(v),relative_pct)))&(local['Escrutado %']>=minimum_pct)]
            else: st.caption('Incluye provincias con escrutinio inferior al mínimo configurado: los márgenes pueden cambiar considerablemente.')
            order=st.selectbox('Orden de los márgenes',['Menor margen relativo','Menos votos adicionales','Provincia'],key='explorer_margin_order_'+mode)
            order_col={'Menor margen relativo':'% sobre válidos actuales','Menos votos adicionales':'Votos adicionales','Provincia':'Provincia'}[order]
            local=local.sort_values(order_col)
            if local.empty:
                st.info('No hay márgenes para esta selección y criterio.')
            else:
                limit=st.selectbox('Filas visibles',[15,30,60,'Todas'],key='explorer_margin_limit_'+mode)
                visible=local if limit=='Todas' else local.head(limit)
                cards=[{'province':row['Provincia'],'incumbent':row['Defiende'],'pct':row['Escrutado %'],'severity':row['Intensidad'],
                    'challengers':[(row['Aspira'],row['Votos adicionales'],row['% sobre válidos actuales'])]} for _,row in visible.iterrows()]
                render_dispute_cards(cards,color)
                st.caption(f'Mostrando {len(visible)} de {len(local)} escenarios de margen. No equivalen a escaños distintos; varios aspirantes pueden disputar la misma plaza.')
                with st.expander('Ver tabla completa de márgenes (opcional)'):
                    st.dataframe(local.drop(columns='Código'),hide_index=True,use_container_width=True)
                st.download_button('Descargar márgenes de la selección (CSV)',local.drop(columns='Código').to_csv(index=False).encode('utf-8-sig'),'margenes-seleccion.csv','text/csv',key='explorer_margins_csv_'+mode)

def render():
    live=mode.startswith('Directo'); stamp=None; meta={}; errors=[]; provinces=[]; turnout=[]
    label=''
    try:
        if mode.startswith('Directo · 29N'):
            label='29N Responde · fuente declarada: Ministerio del Interior'
            raw=public_data()
            if raw.get('disponible') is True and raw.get('tipo')=='provisional':
                reported_pct=raw.get('escrutado')
                if isinstance(reported_pct,(int,float)) and not isinstance(reported_pct,bool) and 0<=reported_pct<=100:
                    meta['counted_pct']=reported_pct
            turnout=public_turnout(raw)
            if raw.get('embargo') and turnout:
                stamp=raw.get('updated_at',raw.get('actualizado'))
            else:
                provinces,errors,stamp=public_snapshot(raw)
        elif mode.startswith('Directo · Generales'):
            label='Generales29N / Color Vivo · Ministerio del Interior'
            if not key: st.info('Configura GENERALES29N_API_KEY en los secretos de Streamlit.'); return
            meta,base=get_manifest(key); stamp=meta.get('generated_at')
            try:
                turnout,turnout_errors=get_turnout(meta,key)
                if turnout_errors and not turnout: errors.append('Participación: no se pudo leer el avance publicado.')
            except Exception:
                errors.append('Participación: no se pudo consultar la publicación.')
            if base:
                provinces,result_errors=get_api(base,key)
                errors.extend(result_errors)
        elif mode.startswith('Histórico'):
            label='Histórico 23J 2023 · Generales29N / Color Vivo'
            if not key: st.info('La fuente histórica necesita una clave gratuita de Generales29N. También puedes importar datos o usar la demostración.'); return
            provinces,errors=get_api(API+'hist/congreso-2023-07/',key,True)
        elif mode=='Demostración ficticia':
            label='DATOS FICTICIOS · no son resultados ni estimaciones'; provinces=demo()
            turnout=[{'scope':'00','hour':'14:00','pct':42.35,'ref':40.47},{'scope':'00','hour':'18:00','pct':56.15,'ref':53.12},{'scope':'36','hour':'14:00','pct':44.15,'ref':42.20},{'scope':'36','hour':'18:00','pct':59.12,'ref':56.83}]
        else:
            label='Archivo aportado por el usuario · procedencia no verificada'
            if upload is None: st.info('Sube un JSON con el formato de ejemplo incluido en el repositorio.'); return
            raw=json.loads(upload.getvalue()); turnout=public_turnout(raw); provinces,errors,stamp=public_snapshot(raw)
    except Exception as e:
        errors.append(str(e) if not isinstance(e, __import__('requests').RequestException) else f'Error de conexión ({type(e).__name__})')
    if live and provinces:
        # Never combine snapshots across publication versions. Keep last good full/partial snapshot separately.
        previous=st.session_state.get('last_'+mode)
        if previous and len(provinces)<len(previous[0]):
            st.warning('La nueva publicación tiene menos provincias utilizables; se conserva la anterior íntegra.')
            provinces,stamp=previous
        else: st.session_state['last_'+mode]=(provinces,stamp)
    elif live and errors and st.session_state.get('last_'+mode):
        provinces,stamp=st.session_state['last_'+mode]; st.warning('Fuente no disponible: mostrando la última lectura válida de esta sesión.')
    st.caption(label+' · '+(f'Publicación: {stamp}' if stamp else 'Hora de publicación no disponible'))
    if meta.get('stale'): st.warning('La fuente señala que los datos no se han actualizado recientemente.')
    if mode=='Demostración ficticia': st.warning('MODO DEMOSTRACIÓN: todos los votos y las candidaturas A–F son ficticios.')
    if errors:
        with st.expander(f'Incidencias de datos ({len(errors)})',expanded=not provinces): st.write('\n\n'.join(errors))
    if not provinces:
        if live or turnout: render_turnout(turnout,live)
        render_majorities([],{},live)
        st.info('A la espera de resultados provinciales válidos. No se muestran escaños estimados ni se sustituyen por datos de prueba. Puedes seleccionar Demostración ficticia.')
        return
    totals,votes,detail,change,warnings=compute(provinces)
    d=pd.DataFrame(detail); c=pd.DataFrame(change); all_seats=sum(totals.values()); valid=sum(p['valid'] for p in provinces)
    if len(provinces)<52: st.warning(f'Cobertura parcial: {len(provinces)} de 52 circunscripciones. El total mostrado no es el resultado nacional completo.')
    if warnings:
        with st.expander('Avisos del motor electoral',expanded=True): st.write('\n\n'.join(warnings))
    color={k:v for p in provinces for k,v in p['colors'].items() if isinstance(v,str) and __import__('re').fullmatch(r'#[0-9A-Fa-f]{6}',v)}
    if meta.get('counted_pct') is not None: st.progress(float(meta['counted_pct'])/100,text=f"Escrutinio nacional comunicado: {meta['counted_pct']} %")
    render_majorities(provinces,color,live,d)
    cols=st.columns(4); cols[0].metric('Circunscripciones',f'{len(provinces)}/52'); cols[1].metric('Escaños asignados',f'{all_seats}/350'); cols[2].metric('Votos válidos recibidos',number(valid)); cols[3].metric('Provincias con margen ≤ umbral',0 if c.empty else c[(c['Votos adicionales']<=c['Votos válidos'].map(lambda v:relative_limit(int(v),relative_pct))) & (c['Escrutado %']>=minimum_pct)]['Código'].nunique())
    party=pd.DataFrame([{'Partido':p,'Escaños':n,'Votos':votes.get(p,0)} for p,n in sorted(totals.items(),key=lambda x:-x[1]) if n])
    if not party.empty:
        st.subheader('Reparto de escaños')
        fig=px.bar(party,x='Escaños',y='Partido',orientation='h',color='Partido',text='Escaños',color_discrete_map=color)
        fig.update_layout(showlegend=False,yaxis={'autorange':'reversed'},height=max(280,32*len(party)),margin=dict(l=0,r=20,t=10,b=10))
        fig.add_vline(x=176,line_dash='dot',annotation_text='Mayoría 176'); st.plotly_chart(fig,use_container_width=True)
        selection=st.multiselect('Sumar escaños de candidaturas (simulador de mayorías)',party['Partido'].tolist())
        if selection:
            n=sum(totals[p] for p in selection); st.metric('Escaños de la selección',n,delta=f'{n-176:+} respecto a 176')
    render_provincial(provinces,d,c,color)
    if live:
        signature=tuple(sorted((p['code'],tuple(sorted(p['votes'].items())),p['blank']) for p in provinces))
        snapshot={(r['Código'],r['Partido']):r['Escaños'] for r in detail}
        histkey='history_'+mode; oldkey='old_'+mode
        old=st.session_state.get(oldkey)
        if old and signature!=old[0]:
            common={k[0] for k in snapshot}&{k[0] for k in old[1]}
            hist=st.session_state.get(histkey,[])
            for k in sorted(set(snapshot)|set(old[1])):
                if k[0] in common and snapshot.get(k,0)!=old[1].get(k,0): hist.append({'Hora de detección':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),'Provincia':PROVINCES[k[0]][0],'Partido':k[1],'Antes':old[1].get(k,0),'Ahora':snapshot.get(k,0)})
            st.session_state[histkey]=hist[-500:]
        st.session_state[oldkey]=(signature,snapshot)
        st.subheader('Cambios de escaño detectados en esta sesión')
        hist=st.session_state.get(histkey,[])
        if hist: st.dataframe(pd.DataFrame(hist[::-1]),hide_index=True,use_container_width=True)
        else: st.caption('Todavía no se han registrado cambios. El historial no persiste al cerrar la sesión.')
    if live or turnout: render_turnout(turnout,live)
    st.caption('Fuentes: [29N Responde](https://29nresponde.es/es/resultados/) · [Generales29N](https://generales29n.com/datos/api/) · [RD 806/2026](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-20742) · [LOREG, art. 163](https://www.boe.es/buscar/act.php?id=BOE-A-1985-11672#a163). Agrupación nacional por siglas exactas, sin fusionar coaliciones distintas.')

@st.fragment(run_every='15s' if refresh and mode.startswith('Directo') else None)
def panel(): render()
panel()
