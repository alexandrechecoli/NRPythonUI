# Funções para a criação dos elementos da interface
# Infelizmante algumas criações (como os popups) ainda estão na parte de 
# 'utils.py'

from click import command
import customtkinter as ctk
from tkinter import filedialog, Toplevel
import json
import datetime
from tkcalendar import Calendar
import os
import tempfile
import threading
from ui_utils import*

#ctk.set_appearance_mode("light")


def init_ui(dic_ui_widgets, dic_ui_data):

    ctk.set_appearance_mode("System")  # Options: "System", "Dark", "Light"
    ctk.set_default_color_theme("dark-blue") 

    app = ctk.CTk()
    app.title("Otimizador de Escalas de Enfermagem")
    app.after(10, lambda: app.state('zoomed')) 
    dic_ui_widgets["widgets"]["app"] = app

    # Main Frame
    main_frame = ctk.CTkFrame(app)
    main_frame.pack(fill="both", expand=True, padx=10, pady=10)

    build_menu(dic_ui_widgets, dic_ui_data) # Cria o menu da aplicação (Arquivo, Editar, etc)
    # Left frame
    left_frame = ctk.CTkFrame(main_frame, width=450)
    left_frame.pack(side="left", fill="y", padx=10, pady=10)
    dic_ui_widgets["widgets"]["left_frame"] = left_frame
    build_left_panel(dic_ui_widgets, dic_ui_data) # Cria os widgets do painel esquerdo

    # Right frame
    right_tab_view = ctk.CTkTabview(main_frame)
    right_tab_view.pack(side="right", fill="both", expand = True, padx = 10, pady = 10)
    dic_ui_widgets["widgets"]["right_tab_view"] = right_tab_view

    
    tab_json      = right_tab_view.add("JSON (Input)")
    tab_resultado = right_tab_view.add("Resultado (Escala)")

    texto_resultado = ctk.CTkTextbox(tab_json, wrap="word", font=("Consolas", 14))
    texto_resultado.pack(fill = "both", expand=True)
    dic_ui_widgets["widgets"]["texto_resultado_json"] = texto_resultado

    resultado_sub_tabs = ctk.CTkTabview(tab_resultado)
    resultado_sub_tabs.pack(fill="both", expand=True)
    tab_enf_dia = resultado_sub_tabs.add("Escala por Enfermeira")
    tab_dia_turno = resultado_sub_tabs.add("Cobertura")

    #frame_tabela_enf = criar_tabela_scroll_2d(tab_enf_dia)
    #frame_tabela_turno = criar_tabela_scroll_2d(tab_dia_turno)
    



    #botao = ctk.CTkButton( app, text = "Adicionar", command = lambda: adicionar_enfermeira(dic_ui_widgets))
    #botao.pack()
    return app

def build_menu(dic_ui_widgets, dic_ui_data):
    menu_bar = ctk.CTkMenu(dic_ui_widgets["widgets"]["app"])
    dic_ui_widgets["widgets"]["app"].configure(menu=menu_bar)

    file_menu = ctk.CTkMenu(menu_bar, tearoff=0)
    file_menu.add_command(label="Novo", command=lambda: print("Novo"))
    file_menu.add_command(label="Abrir", command=lambda: print("Abrir"))
    file_menu.add_command(label="Salvar", command=lambda: print("Salvar"))
    file_menu.add_separator()
    file_menu.add_command(label="Sair", command=dic_ui_widgets["widgets"]["app"].quit)
    menu_bar.add_cascade(label="Arquivo", menu=file_menu)

# Painel da esquerda: onde ficam os campos de entrada e botões de ação
def build_left_panel(dic_ui_widgets, dic_ui_data):

    campos_left_frame = ctk.CTkFrame(dic_ui_widgets["widgets"]["left_frame"], fg_color = "transparent")
    campos_left_frame.pack(fill = "x", pady = 5)
    dic_ui_widgets["widgets"]["campos_left_frame"] = campos_left_frame

    build_left_panel_top(dic_ui_widgets, dic_ui_data)
    build_left_panel_bottom(dic_ui_widgets, dic_ui_data)
       
# Painel da esquerda - parte superior
def build_left_panel_top(dic_ui_widgets, dic_ui_data):
    
    LARGURA_LABEL = 170
    for label_text, key in [("Data Inicial:", "data_inicio"), ("Data Final:", "data_fim")]:
        linha     = ctk.CTkFrame(dic_ui_widgets["widgets"]["campos_left_frame"], fg_color = "transparent")
        linha.pack(anchor="w", pady=5, fill="x")
        ctk.CTkLabel(linha, text = label_text, width = LARGURA_LABEL, anchor="w").pack(side="left", padx=5)
        
        # Chaves dic input
        # "in_data_inicio", "in_data_fim"
        # "in_n_enfermeiras", 
        # "in_turnos"
        # "in_M"
        # "in_min_folga_domingo"
        # "in_Lmax"

        sv = ctk.StringVar()
        #sv.trace_add("write", triggers_reais)
        ent = ctk.CTkEntry(linha, width=110, textvariable=sv)
        ent.pack(side="left", padx=2)
        dic_ui_widgets["widgets"]["in_" + key] = ent

        ctk.CTkButton(linha, text = "📅", width=30, command=lambda e=ent: abrir_calendario(dic_ui_widgets,dic_ui_data, e)).pack(side="left", padx=5)
        #entrada_vars[key] = ent

    campos = [("n_enfermeiras", "N° Enfermeiras"), ("turnos", "N° Turnos"), ("M", "Máx. dias consecutivos"), 
              ("min_folga_domingo", "Mín. folgas domingo"), ("Lmax", "Máx. violações turno-extra")]

    for var, texto in campos:
        linha = ctk.CTkFrame(dic_ui_widgets["widgets"]["campos_left_frame"], fg_color="transparent")
        linha.pack(anchor="w", pady=3, fill="x")
        ctk.CTkLabel(linha, text=texto, width=LARGURA_LABEL, anchor="w").pack(side="left", padx=5)
        sv = ctk.StringVar()
        sv.trace_add("write", triggers_reais)

        vcmd = (dic_ui_widgets["widgets"]["campos_left_frame"].register(check_inteiro),"%P")

        entrada = ctk.CTkEntry(linha, width=110, textvariable=sv, validate="key", validatecommand=vcmd)
        entrada.pack(side="left", padx=2)
        dic_ui_widgets["widgets"]["in_" + var] = entrada

# Painel da esquerda - campo inferior
def build_left_panel_bottom(dic_ui_widgets, dic_ui_data):

    ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="Inserir Demanda!!", command = lambda: abrir_popup_demanda(dic_ui_widgets, dic_ui_data)).pack(pady = 5, fill="x", padx=5)
    ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="Adicionar Enfermeira", command = lambda: abrir_popup_enfermeira(dic_ui_widgets, dic_ui_data)).pack(pady=5, fill="x", padx=5)
    ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="🧪 Injetar Dados de Teste", fg_color="#B8860B", hover_color="#DAA520").pack(pady=10, fill="x", padx=5)
    ctk.CTkLabel(dic_ui_widgets["widgets"]["left_frame"],  text="Enfermeiras Adicionadas:", font=("", 12, "bold")).pack(pady=(10, 0))

    btn_executar = ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="Executar Solver e Mostrar Resultados",height=40, fg_color="#2C8C3C", hover_color="#1e5c29")
    btn_executar.pack(side="bottom", pady=(10, 15), fill="x", padx=5)

    # Botões de debug ####
    btn_teste_rafa = ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="Teste Rafa", command=lambda: teste_rafa(dic_ui_widgets, dic_ui_data), height=40, fg_color="#2C8C3C", hover_color="#1e5c29")
    btn_teste_rafa.pack(side = "bottom", pady=(10, 15), fill="x", padx=5)

    btn_teste_leo = ctk.CTkButton(dic_ui_widgets["widgets"]["left_frame"], text="Teste Leo", command=lambda: teste_leo(dic_ui_widgets, dic_ui_data), height=40, fg_color="#2C8C3C", hover_color="#1e5c29")
    btn_teste_leo.pack(side = "bottom", pady=(10, 15), fill="x", padx=5)

    ###

    f_solver = ctk.CTkFrame(dic_ui_widgets["widgets"]["left_frame"], fg_color="transparent")
    f_solver.pack(side="bottom", fill="x", padx=5)
    ctk.CTkLabel(f_solver, text="Pasta para Resultado:", font=("", 12, "bold")).pack(pady=(0, 2))
    f_pasta = ctk.CTkFrame(f_solver, fg_color="transparent")
    f_pasta.pack(fill="x")
    entrada_pasta = ctk.CTkEntry(f_pasta)
    entrada_pasta.pack(side="left", expand=True, padx=(0, 5))
    ctk.CTkButton(f_pasta, text="📁", width=40, command = lambda: [entrada_pasta.delete(0, "end"), entrada_pasta.insert(0, filedialog.askdirectory())]).pack(side="left")

    painel_enfermeiras = ctk.CTkScrollableFrame(dic_ui_widgets["widgets"]["left_frame"])
    painel_enfermeiras.pack(side="top", fill="both", expand=True, padx=5, pady=5)
    dic_ui_widgets["widgets"]["painel_enfermeiras"] = painel_enfermeiras
