"""
Styles CSS pour l'interface Textual.
"""

CSS = """
Screen {
    layout: vertical;
    background: #000000;
    color: #cccccc;
    overflow-y: auto;
}
Header {
    background: #000000;
    color: #888888;
    dock: top;
}
Footer {
    background: #000000;
    color: #888888;
    dock: bottom;
}
Input {
    background: #111111;
    color: #cccccc;
    border: solid #333333;
    width: 100%;
    height: 3;
}
Input:focus {
    border: solid #006600;
}
Button {
    min-width: 18;
    margin: 0 1;
    height: 3;
}
Button.-success {
    background: #006600;
    color: #ffffff;
}
Button.-success:hover {
    background: #009900;
}
Button.-error {
    background: #660000;
    color: #ffffff;
}
Button.-error:hover {
    background: #990000;
}
Button.-primary {
    background: #000066;
    color: #ffffff;
}
Button.-primary:hover {
    background: #000099;
}

/* Conteneurs compacts */
#hardware_info {
    width: 100%;
    height: 3;
    border: solid #444400;
    padding: 0 1;
    color: #ffff88;
    background: #111100;
}
#input_container {
    width: 100%;
    height: 5;
    padding: 0 1;
    layout: horizontal;
    align: center middle;
    background: #0a0a0a;
}
#prompt {
    width: auto;
    color: #cccccc;
    margin-right: 1;
}
#input_obj {
    width: 1fr;
}
#button_row {
    width: 100%;
    height: 3;
    layout: horizontal;
    align: center middle;
    padding: 0 1;
}
#status {
    width: 100%;
    height: 3;
    border: solid #004400;
    padding: 0 1;
    color: #00ff00;
    background: #001100;
}
#parallax_info {
    width: 100%;
    height: 3;
    border: solid #440044;
    padding: 0 1;
    color: #ff88ff;
    background: #110011;
}
#log {
    width: 100%;
    height: 1fr;
    border: solid #004400;
    padding: 0 1;
    overflow-y: auto;
    color: #cccccc;
    background: #000000;
}

#row_azimut {
    width: 100%;
    height: 5;
    padding: 0 1;
    layout: horizontal;
    align: center middle;
    background: #0a0a0a;
}
#prompt_azimut {
    width: auto;
    color: #cccccc;
    margin-right: 1;
}
#input_azimut {
    width: 1fr;
}


/* Styles pour les modales */
#config_container, #confirm_container {
    width: 50;
    height: auto;
    border: thick #ffffff;
    background: #222222;
    padding: 1;
    layout: vertical;
}
#config_title, #confirm_msg {
    text-align: center;
    text-style: bold;
    color: #00ff00;
    margin-bottom: 1;
}
#confirm_msg {
    color: #ff4444;
}
#lbl_seuil_cfg, #lbl_int_cfg {
    color: #cccccc;
}
#input_seuil_cfg, #input_intervalle_cfg {
    margin-bottom: 1;
}
#cfg_buttons, #confirm_buttons {
    width: 100%;
    height: auto;
    margin-top: 1;
    layout: horizontal;
    align: center middle;
}
"""