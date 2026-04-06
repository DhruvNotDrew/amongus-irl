# ඞ Among Us IRL: Streamlit Pro

An interactive, real-time game coordinator for "Among Us" played in real life. This app handles role assignment, task tracking, sabotage mechanics, and emergency meetings with a robust **Atomic Sync** system to prevent data corruption.

---

## 🚀 Key Features

* **Atomic State Management:** Uses temporary file swapping to ensure the `game_state.json` never suffers from "extra bracket" syntax errors.
* **Real-Time Sync:** Powered by `streamlit-autorefresh` to keep all players in sync every 3 seconds.
* **Emergency System:** Includes a 60-second synchronized countdown timer for all meetings.
* **Win Detection:** Automated logic ends the game the moment the Impostor is voted out or crew parity is reached.
* **Role-Specific Dashboards:** * **Crewmates:** Track tasks and report bodies.
    * **Impostors:** Access Kill and Sabotage cooldowns.
    * **Operator:** Full "God Mode" to start games, reset servers, and tally votes.

