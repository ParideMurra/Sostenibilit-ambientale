import streamlit as st
import pandas as pd
import json

# --- 1. CONFIGURAZIONE ---
# Imposta il titolo della scheda del browser e usa tutto lo spazio disponibile sulla pagina
st.set_page_config(page_title="Qualità Aria Milano", layout="wide")
st.title("Analisi Qualità dell'Aria a Milano (2015-2025)")

# --- 2. DESCRIZIONE INQUINANTI ---
# Creiamo una sezione informativa per l'utente prima di mostrare i dati
st.header("1) Conoscere gli Inquinanti")
col_a, col_b, col_c = st.columns(3) # Divide la riga in 3 colonne uguali

with col_a:
    st.info("**PM10**: è un insieme di minuscole particelle inquinanti nell’aria, con diametro inferiore a 10 micrometri. Proviene soprattutto da traffico, riscaldamento e industrie. È pericoloso perché può essere inalato e irritare le vie respiratorie. Può peggiorare asma e bronchiti e aumentare il rischio di malattie cardiache. Bambini, anziani e persone fragili sono i più a rischio.")
with col_b:
    st.info("**NO2**: è un gas inquinante prodotto soprattutto da traffico e combustioni. Si forma quando i combustibili bruciano ad alte temperature. È irritante per le vie respiratorie e può causare tosse e difficoltà a respirare. Peggiora asma e altre malattie polmonari. Un’esposizione prolungata aumenta il rischio di problemi respiratori.")
with col_c:
    st.info("**O3**: è un gas che si forma nell’aria quando inquinanti come NO₂ reagiscono con la luce solare. È più presente nei mesi caldi e nelle ore soleggiate. A livello del suolo è inquinante e dannoso per la salute. Può causare irritazione a occhi e gola e difficoltà respiratorie. Peggiora asma e altri problemi polmonari.")

# --- 3. FUNZIONE DI CARICAMENTO ---
@st.cache_data #salva i dati in memoria così l'app non deve rileggere i file ogni volta che clicchi un filtro
def carica_tutto():
    # genera automaticamente i nomi file da aria15.json a aria25.json (evita di scriverli a mano)
    nomi_file = [f"aria{i}.json" for i in range(15, 26)]
    
    lista_df = []
    for f in nomi_file:
        try:
            # Prova a leggere il file JSON e lo aggiunge alla lista
            temp_df = pd.read_json(f)
            lista_df.append(temp_df)
        except:
            # Se un anno manca, ignora l'errore e va avanti col prossimo
            continue
    
    # Se la lista è rimasta vuota, mostra un errore e ferma
    if not lista_df:
        st.error("Nessun file json trovato nella cartella!")
        return pd.DataFrame()

    # Incolla tutti i file annuali uno sopra l'altro per creare un unico database
    df_totale = pd.concat(lista_df, ignore_index=True)
    
    # PULIZIA DATI: Trasforma i valori in numeri e le date in formato "Data" (altrimenti Python li legge come testo)
    df_totale['valore'] = pd.to_numeric(df_totale['valore'], errors='coerce') 
    df_totale['data'] = pd.to_datetime(df_totale['data']) 
    df_totale['anno'] = df_totale['data'].dt.year # Estrae l'anno dalla data per raggrupparli dopo
    df_totale = df_totale.dropna(subset=['valore']) # Rimuove le righe dove il sensore non ha registrato nulla

    # TRADUZIONE ID -> NOMI STAZIONI
    try:
        # Apriamo il file che contiene la mappa delle stazioni di Milano
        with open('dati_milano.json', 'r', encoding='utf-8') as f_stazioni:
            stazioni_json = json.load(f_stazioni)
            # Crea un dizionario "traduttore": es. {501: "Viale Marche"}
            nomi_mappa = {int(s['properties']['id_amat']): s['properties']['nome'] 
                          for s in stazioni_json['features']}
        
        # Trasforma l'ID della stazione in numero intero pulito
        df_totale['stazione_id'] = pd.to_numeric(df_totale['stazione_id'], errors='coerce').fillna(0).astype(int)
        # Usa il "traduttore" per creare una nuova colonna con i nomi delle vie
        df_totale['nome_stazione'] = df_totale['stazione_id'].map(nomi_mappa)
        
        # Se un ID non viene trovato nel traduttore, scrivi l'ID come stringa per non lasciare vuoto
        df_totale['nome_stazione'] = df_totale['nome_stazione'].fillna(df_totale['stazione_id'].astype(str))
        
    except Exception as e:
        # Se il file delle stazioni è rotto o manca, avvisa l'utente ma non blocca l'app
        st.warning(f"Nota: Nomi stazioni non caricati (Errore: {e})")
        df_totale['nome_stazione'] = df_totale['stazione_id'].astype(str)
    
    return df_totale

# Eseguiamo effettivamente la funzione sopra
df = carica_tutto()

# Se non ci sono dati, l'app si ferma qui
if df.empty:
    st.stop()

# --- 4. BARRA LATERALE (I FILTRI) ---
st.sidebar.header("Filtri di Analisi")
# Trova tutti gli inquinanti diversi presenti nel database e crea il menu a tendina
inquinanti_disponibili = sorted(df['inquinante'].unique())
inq_sel = st.sidebar.selectbox("Scegli Inquinante", inquinanti_disponibili)

# Trova tutte le stazioni e crea il menu a tendina
stazioni_disponibili = sorted(df['nome_stazione'].dropna().unique())
staz_sel = st.sidebar.selectbox("Scegli Stazione", stazioni_disponibili)

# --- 5. GRAFICO 1: STORIA (11 ANNI) ---
st.header(f"2) Com'è cambiato il {inq_sel} negli anni?")
# Calcola la media dei valori raggruppandoli per anno
media_per_anno = df[df['inquinante'] == inq_sel].groupby('anno')['valore'].mean()
st.line_chart(media_per_anno) # Disegna la linea del tempo
st.write("*Se la linea scende, la qualità dell'aria sta migliorando.*")

# --- 6. GRAFICO 2: LE ZONE PEGGIORI ---
st.header(f"3) Le 5 stazioni con i valori medi più alti ({inq_sel})")
# Fa la media per ogni stazione, le ordina dalla più alta alla più bassa e prende le prime 5
classifica = df[df['inquinante'] == inq_sel].groupby('nome_stazione')['valore'].mean().sort_values(ascending=False).head(5)
st.bar_chart(classifica) # Disegna le barre

# --- 7. GRAFICO 3: DETTAGLIO ULTIMO ANNO ---
st.header(f"4) Dettaglio giornaliero a {staz_sel}")
ultimo_anno = int(df['anno'].max()) # Trova l'anno più recente nei dati
# Filtra per mostrare solo i dati della stazione scelta nell'ultimo anno
dati_stazione = df[(df['nome_stazione'] == staz_sel) & 
                   (df['inquinante'] == inq_sel) & 
                   (df['anno'] == ultimo_anno)].sort_values('data')

if not dati_stazione.empty:
    # Mostra l'andamento giorno per giorno
    st.line_chart(dati_stazione.set_index('data')['valore'])
    st.caption(f"Dati giornalieri rilevati nel {ultimo_anno}.")
else:
    st.warning(f"Non ci sono dati per la stazione {staz_sel} nell'anno {ultimo_anno}.")