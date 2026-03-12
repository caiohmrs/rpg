import streamlit as st
import json
import re
import random
import time
from groq import Groq
from supabase import create_client

# --- 1. CONFIGURAÇÕES E CONEXÕES ---
GROQ_API_KEY = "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"
SUPABASE_URL = "https://jpqiheaclsuvjqtfjuqt.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImpwcWloZWFjbHN1dmpxdGZqdXF0Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzMzMjg5NDMsImV4cCI6MjA4ODkwNDk0M30.rI_69Z-5vPqp7kI8vSzrpaEOXzfNJKG-pGNnjsu00EY"

client_groq = Groq(api_key=GROQ_API_KEY)
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

st.set_page_config(page_title="RPG IA - Chronicles", layout="wide")

# --- 2. LÓGICA DE PROGRESSÃO (XP E NÍVEL) ---

def calcular_xp_proximo_nivel(nivel):
    return nivel * 100

def check_level_up(char_data):
    xp_atual = char_data.get('xp', 0)
    nivel_atual = char_data.get('level', 1)
    xp_necessario = calcular_xp_proximo_nivel(nivel_atual)
    
    if xp_atual >= xp_necessario:
        novo_nivel = nivel_atual + 1
        xp_restante = xp_atual - xp_necessario
        novo_hp_max = char_data.get('hp_max', 100) + 20
        
        supabase.table("characters").update({
            "level": novo_nivel,
            "xp": xp_restante,
            "hp_max": novo_hp_max,
            "hp_current": novo_hp_max
        }).eq("id", char_data['id']).execute()
        
        st.balloons()
        st.success(f"✨ LEVELL UP! {char_data['name']} alcançou o nível {novo_nivel}!")
        time.sleep(2)
        st.rerun()

# --- 3. MOTOR DO JOGO ---

def engine_rpg(char_id, acao_usuario, resultado_dado=None, modificador=0, atributo_usado=""):
    char = supabase.table("characters").select("*").eq("id", char_id).single().execute().data
    logs = supabase.table("game_logs").select("role, content").eq("character_id", char_id).order("created_at", desc=True).limit(6).execute().data
    historico = [{"role": l["role"], "content": l["content"]} for l in reversed(logs)]

    if resultado_dado:
        total = resultado_dado + modificador
        conteudo_input = f"[SISTEMA: O jogador rolou D20 + {modificador} ({atributo_usado}). Total: {total}. Narre o desfecho.]"
    else:
        conteudo_input = acao_usuario

    system_prompt = f"""
    Você é um mestre de RPG de Temas variados e continuos, focados em fantasia e horror.
    Personagem: {char.get('name')} | Nível: {char.get('level', 1)} | Classe: {char.get('class')}
    Stats: FOR:{char.get('str', 10)} | DES:{char.get('dex', 10)} | INT:{char.get('int', 10)} | CON:{char.get('con', 10)}
    HP: {char.get('hp_current', 100)}/{char.get('hp_max', 100)}
    
    RECOMPENSAS DE XP:
    - Ao final de um desafio ou conversa importante, dê XP: UPDATE_STATUS: {{"xp": 20}}
    - Pequenas ações: 5-10 XP | Combates/Desafios: 20-40 XP.
    
    DIRETRIZES:
    1. Se houver risco, pare com: PEDIR_DADO:FOR (ou DES, INT, CON).
    2. Para atualizações de estado: UPDATE_STATUS: {{"hp": 80, "xp": 15, "location": "Vila", "inventory": ["Item"]}}
    """

    chat_completion = client_groq.chat.completions.create(
        messages=[{"role": "system", "content": system_prompt}, *historico, {"role": "user", "content": conteudo_input}],
        model="llama-3.1-8b-instant",
        temperature=0.8,
    )
    resposta = chat_completion.choices[0].message.content
    
    supabase.table("game_logs").insert({"character_id": char_id, "role": "user", "content": conteudo_input}).execute()
    supabase.table("game_logs").insert({"character_id": char_id, "role": "assistant", "content": resposta}).execute()
    return resposta

# --- 4. ANIMAÇÃO DO DADO ---

def animacao_dado(modificador):
    placeholder = st.empty()
    for _ in range(10):
        v = random.randint(1, 20)
        placeholder.markdown(f'<div style="text-align:center;"><div style="display:inline-block; width:60px; height:60px; background:#4a0404; color:white; border:2px solid #ffd700; line-height:60px; font-size:25px; font-weight:bold; border-radius:10px;">{v}</div></div>', unsafe_allow_html=True)
        time.sleep(0.08)
    
    resultado = random.randint(1, 20)
    total = resultado + modificador
    placeholder.markdown(f"""
        <div style="text-align:center; padding:10px; background:#1a1a1a; border-radius:10px; border: 1px solid #333;">
            <div style="display:inline-block; width:80px; height:80px; background:#004d00; color:white; border:3px solid #ffd700; line-height:80px; font-size:35px; font-weight:bold; border-radius:10px;">{resultado}</div>
            <h3 style="color:#ffd700; margin-top:10px;">Total: {total} ({resultado} + {modificador})</h3>
        </div>
    """, unsafe_allow_html=True)
    time.sleep(1.5)
    placeholder.empty()
    return resultado

# --- 5. INTERFACE PRINCIPAL ---

if 'char_id' not in st.session_state: st.session_state.char_id = None

if st.session_state.char_id is None:
    st.title("🧙‍♂️ Chronicles RPG")
    id_fixo = '00000000-0000-0000-0000-000000000000'
    
    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader("Seus Heróis")
        chars = supabase.table("characters").select("*").eq("user_id", id_fixo).execute().data
        for c in chars:
            with st.expander(f"📜 {c.get('name')} - Nível {c.get('level', 1)}"):
                st.write(f"💪 FOR:{c.get('str', 10)} | 🏃 DES:{c.get('dex', 10)} | 🧠 INT:{c.get('int', 10)} | 🛡️ CON:{c.get('con', 10)}")
                st.write(f"✨ XP: {c.get('xp', 0)} / {calcular_xp_proximo_nivel(c.get('level', 1))}")
                col_a, col_b = st.columns(2)
                if col_a.button("Jogar", key=f"play_{c['id']}"):
                    st.session_state.char_id = c['id']; st.rerun()
                if col_b.button("Excluir", key=f"del_{c['id']}"):
                    supabase.table("game_logs").delete().eq("character_id", c['id']).execute()
                    supabase.table("characters").delete().eq("id", c['id']).execute()
                    st.rerun()
    with c2:
        st.subheader("Novo Herói")
        with st.form("novo_char"):
            nome = st.text_input("Nome:")
            classe = st.selectbox("Classe:", ["Inquisidor", "Ladino", "Guerreiro"])
            f = st.slider("Força", 5, 18, 10); d = st.slider("Destreza", 5, 18, 10)
            i = st.slider("Inteligência", 5, 18, 10); co = st.slider("Constituição", 5, 18, 10)
            if st.form_submit_button("Criar"):
                supabase.table("characters").insert({
                    "user_id": id_fixo, "name": nome, "class": classe, "str": f, "dex": d, "int": i, "con": co,
                    "hp_current": 100, "hp_max": 100, "xp": 0, "level": 1, "inventory": [], "current_location": "Vila Sombria"
                }).execute()
                st.rerun()

else:
    # JOGO ATIVO
    char_data = supabase.table("characters").select("*").eq("id", st.session_state.char_id).single().execute().data
    check_level_up(char_data) # Monitor de Level Up
    
    with st.sidebar:
        st.header(f"🎭 {char_data.get('name')}")
        st.caption(f"Nível {char_data.get('level', 1)} {char_data.get('class')}")
        
        # UI de Vida e XP
        hp_max = char_data.get('hp_max', 100)
        st.progress(char_data.get('hp_current', 100)/hp_max, text=f"HP: {char_data.get('hp_current')}/{hp_max}")
        
        prox_xp = calcular_xp_proximo_nivel(char_data.get('level', 1))
        st.progress(min(char_data.get('xp', 0)/prox_xp, 1.0), text=f"XP: {char_data.get('xp', 0)}/{prox_xp}")
        
        st.markdown("---")
        for label, key in [("💪 FOR", "str"), ("🏃 DES", "dex"), ("🧠 INT", "int"), ("🛡️ CON", "con")]:
            val = char_data.get(key, 10)
            mod = (val - 10) // 2
            st.write(f"{label}: **{val}** ({'+' if mod >= 0 else ''}{mod})")
            
        if st.button("Sair do Jogo", use_container_width=True):
            st.session_state.char_id = None; st.rerun()

    st.markdown(f"### 📍 {char_data.get('current_location')}")
    logs = supabase.table("game_logs").select("role, content").eq("character_id", st.session_state.char_id).order("created_at", desc=False).execute().data
    
    for log in logs:
        txt = re.sub(r"(UPDATE_STATUS:.*|PEDIR_DADO:.*)", "", log['content']).strip()
        if txt:
            with st.chat_message(log['role']): st.write(txt)

    # Lógica de Dados
    if logs and "PEDIR_DADO:" in logs[-1]['content']:
        attr = logs[-1]['content'].split("PEDIR_DADO:")[1].split()[0].strip()
        mapa = {"FOR": "str", "DES": "dex", "INT": "int", "CON": "con"}
        val = char_data.get(mapa.get(attr, "str"), 10)
        mod = (val - 10) // 2
        if st.button(f"🎲 Teste de {attr} (Bônus: +{mod})", type="primary", use_container_width=True):
            res = animacao_dado(mod)
            engine_rpg(st.session_state.char_id, "Rolagem efetuada.", res, mod, attr)
            st.rerun()
    else:
        if prompt := st.chat_input("O que você faz?"):
            with st.chat_message("user"): st.write(prompt)
            res_ia = engine_rpg(st.session_state.char_id, prompt)
            
            # Processar Updates de Status
            upd_match = re.search(r"UPDATE_STATUS:\s*({.*})", res_ia)
            if upd_match:
                data = json.loads(upd_match.group(1))
                updates = {}
                if 'hp' in data: updates['hp_current'] = data['hp']
                if 'location' in data: updates['current_location'] = data['location']
                if 'xp' in data: updates['xp'] = char_data.get('xp', 0) + data['xp']
                if 'inventory' in data:
                    updates['inventory'] = list(set(char_data.get('inventory', []) + data['inventory']))
                
                if updates:
                    supabase.table("characters").update(updates).eq("id", st.session_state.char_id).execute()
            st.rerun()