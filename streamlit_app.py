import streamlit as st
import json
import os
import time
import random
import tempfile
from streamlit_autorefresh import st_autorefresh

# --- CONFIGURATION ---
DB_FILE = "game_state.json"
HEARTBEAT_THRESHOLD = 15
KILL_COOLDOWN = 30
SABOTAGE_COOLDOWN = 60
MEETING_DURATION = 120  # Added for countdown support

st.set_page_config(page_title="ඞ AMONG US IRL", layout="wide")
st_autorefresh(interval=3000, key="global_sync")

# --- DATABASE HELPERS ---
def load_state():
    try:
        if not os.path.exists(DB_FILE) or os.stat(DB_FILE).st_size == 0:
            return reset_state_data()
        with open(DB_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, PermissionError):
        time.sleep(0.1)
        return load_state()

def save_state(state):
    dir_name = os.path.dirname(os.path.abspath(DB_FILE))
    fd, temp_path = tempfile.mkstemp(dir=dir_name, text=True)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(state, f, indent=4)
        os.replace(temp_path, DB_FILE)
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        st.error(f"Save failed: {e}")

def reset_state_data():
    new_state = {
        "game_active": False,
        "tasks_completed": 0,
        "total_tasks": 15,
        "emergency_active": False,
        "meeting_start_time": 0, # Added for timer
        "sabotage_active": False,
        "last_kill_time": 0,
        "last_sabotage_time": 0,
        "votes": {}, 
        "players": {}, 
        "last_ejected": None,
        "winner": None
    }
    save_state(new_state)
    return new_state

state = load_state()

# --- CRITICAL: WIN CONDITION CHECKER ---
# This runs every refresh to ensure the game ends the moment logic is met
if state["game_active"] and not state["winner"]:
    alive_players = [p for p in state["players"].values() if p.get("alive", True)]
    imps = [p for p in alive_players if p["role"] == "Impostor"]
    crews = [p for p in alive_players if p["role"] == "Crewmate"]

    if not imps and len(state["players"]) > 0:
        state["winner"] = "Crewmates"
        save_state(state)
    elif len(imps) >= len(crews) and len(state["players"]) > 0:
        state["winner"] = "Impostors"
        save_state(state)

# --- SESSION & LOGIN ---
if "user_name" not in st.session_state:
    st.session_state.user_name = ""

# Auto-logout if the server was reset but the user session remained
if st.session_state.user_name and st.session_state.user_name not in state["players"]:
    st.session_state.user_name = ""

user_name = st.session_state.user_name

with st.sidebar:
    st.title("Comms Link 🛰️")
    if not user_name:
        name_input = st.text_input("Enter Name:").strip()
        if st.button("Join Game"):
            if name_input and name_input not in state["players"]:
                state["players"][name_input] = {
                    "role": "Crewmate", 
                    "alive": True, 
                    "last_seen": time.time()
                }
                st.session_state.user_name = name_input
                save_state(state)
                st.rerun()
    else:
        st.success(f"Online: **{user_name}**")
        if user_name in state["players"]:
            state["players"][user_name]["last_seen"] = time.time()
            save_state(state)
        
        if st.button("Leave Game"):
            state["players"].pop(user_name, None)
            st.session_state.user_name = ""
            save_state(state)
            st.rerun()
    
    st.divider()
    view_mode = st.radio("Access Level", ["Player", "Operator"])

# --- GLOBAL GAME OVERLAYS ---
if state["winner"]:
    st.title(f"🎊 {state['winner'].upper()} VICTORY 🎊")
    st.balloons()
    if view_mode == "Operator" and st.button("Reset Game Server"):
        reset_state_data()
        st.rerun()
    st.stop()

if state["emergency_active"]:
    st.error("🚨 EMERGENCY MEETING CALLED")
    
    # Timer logic
    elapsed = time.time() - state.get("meeting_start_time", 0)
    remaining = int(max(0, MEETING_DURATION - elapsed))
    st.subheader(f"Time Remaining: {remaining}s")
    st.progress(remaining / MEETING_DURATION)

    alive_players = [p for p, d in state["players"].items() if d.get("alive", True)]
    
    c1, c2 = st.columns([2, 1])
    with c1:
        if user_name in state["players"] and state["players"][user_name].get("alive", True):
            if user_name in state["votes"]:
                st.info(f"Voted for: {state['votes'][user_name]}")
            else:
                vote = st.selectbox("Suspect:", ["Skip"] + alive_players)
                if st.button("Confirm Vote"):
                    state["votes"][user_name] = vote
                    save_state(state)
                    st.rerun()
        else:
            st.warning("Ghosts cannot vote.")

    with c2:
        st.subheader("Vote Tracking")
        for p in state["players"]:
            st.write(f"{'✅' if p in state['votes'] else '⌛'} {p}")

    if view_mode == "Operator" or remaining == 0:
        if st.button("Tally & End Meeting") or (remaining == 0 and state["emergency_active"]):
            if state["votes"]:
                v_list = [v for v in state["votes"].values() if v != "Skip"]
                if v_list:
                    target = max(set(v_list), key=v_list.count)
                    if v_list.count(target) > 1 or len(v_list) == 1:
                        state["players"][target]["alive"] = False
                        state["last_ejected"] = f"{target} was ejected."
                else:
                    state["last_ejected"] = "No one was ejected (Skip/Tie)."
            
            state["emergency_active"] = False
            state["votes"] = {}
            state["last_kill_time"] = 0
            state["last_sabotage_time"] = 0
            save_state(state)
            st.rerun()
    st.stop()

# --- OPERATOR DASHBOARD ---
if view_mode == "Operator":
    st.header("🕹️ Command Console")
    
    with st.expander("Player Roster", expanded=True):
        for p, data in state["players"].items():
            last_seen = data.get("last_seen", time.time())
            is_active = (time.time() - last_seen) < HEARTBEAT_THRESHOLD
            status = ":green[●]" if is_active else ":red[●]"
            st.write(f"{status} **{p}** | Role: {data['role']} | Alive: {data['alive']}")

    if not state["game_active"]:
        state["total_tasks"] = st.number_input("Total Tasks to Win", 1, 100, 15)
        if st.button("START MISSION", type="primary"):
            p_list = list(state["players"].keys())
            if len(p_list) < 2:
                st.error("Need at least 2 players.")
            else:
                imp = random.choice(p_list)
                for p in p_list:
                    state["players"][p]["role"] = "Impostor" if p == imp else "Crewmate"
                    state["players"][p]["alive"] = True
                state["game_active"] = True
                state["tasks_completed"] = 0
                state["winner"] = None
                save_state(state)
                st.rerun()
    else:
        st.metric("Task Progress", f"{state['tasks_completed']}/{state['total_tasks']}")
        st.progress(state["tasks_completed"] / state["total_tasks"])
        if st.button("Force Global Reset"):
            reset_state_data()
            st.rerun()

# --- PLAYER DASHBOARD ---
else:
    if not state["game_active"]:
        st.info("Waiting for Command to start the mission...")
    else:
        me = state["players"].get(user_name)
        if not me:
            st.warning("Join via sidebar to participate.")
            st.stop()

        role_color = "red" if me["role"] == "Impostor" else "blue"
        st.title(f"Role: :{role_color}[{me['role']}]")
        
        if not me.get("alive", True):
            st.error("👻 YOU ARE A GHOST")
        
        if state["last_ejected"]:
            st.toast(state["last_ejected"])

        if state["sabotage_active"]:
            st.warning("⚠️ CRITICAL SABOTAGE: LIGHTS OUT")
            if st.button("🔧 FIX LIGHTS", type="primary", use_container_width=True):
                state["sabotage_active"] = False
                save_state(state)
                st.rerun()
            st.stop()

        st.subheader("Mission Progress")
        st.progress(state["tasks_completed"] / state["total_tasks"])
        
        c1, c2 = st.columns(2)
        with c1:
            if me.get("alive", True) and st.button("✅ TASK DONE", use_container_width=True):
                state["tasks_completed"] += 1
                if state["tasks_completed"] >= state["total_tasks"]:
                    state["winner"] = "Crewmates"
                save_state(state)
                st.rerun()
            
            if st.button("📢 REPORT/EMERGENCY", use_container_width=True):
                state["emergency_active"] = True
                state["meeting_start_time"] = time.time() # Start the timer
                save_state(state)
                st.rerun()

        if me["role"] == "Impostor" and me.get("alive", True):
            st.divider()
            st.subheader("🔪 Sabotage & Kill")
            
            since_kill = time.time() - state.get("last_kill_time", 0)
            k_wait = int(max(0, KILL_COOLDOWN - since_kill))
            
            targets = [p for p, d in state["players"].items() if d.get("alive", True) and p != user_name]
            target = st.selectbox("Select Target", targets)
            
            if k_wait > 0:
                st.button(f"Kill Cooldown: {k_wait}s", disabled=True, use_container_width=True)
            else:
                if st.button("EXECUTE KILL", type="primary", use_container_width=True):
                    state["players"][target]["alive"] = False
                    state["last_kill_time"] = time.time()
                    save_state(state)
                    st.rerun()

            since_sab = time.time() - state.get("last_sabotage_time", 0)
            s_wait = int(max(0, SABOTAGE_COOLDOWN - since_sab))
            
            if s_wait > 0:
                st.button(f"Sabotage Cooldown: {s_wait}s", disabled=True, use_container_width=True)
            else:
                if st.button("🧨 TRIGGER SABOTAGE", use_container_width=True):
                    state["sabotage_active"] = True
                    state["last_sabotage_time"] = time.time()
                    save_state(state)
                    st.rerun()