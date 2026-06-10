import customtkinter as ctk
from tkinter import filedialog, Toplevel
import json
import datetime
from tkcalendar import Calendar
import os
import tempfile
import threading

# --- TENTATIVA DE IMPORTAÇÃO DO PILLOW (Para exportar PDF) ---
try:
    from PIL import ImageGrab, Image
    PILLOW_OK = True
except ImportError:
    PILLOW_OK = False
    print("Aviso: 'Pillow' não instalado. Exportação de PDF indisponível.")

# --- TENTATIVA DE IMPORTAÇÃO DO PANDAS (Para ler os resultados) ---
try:
    import pandas as pd
except ImportError:
    pd = None
    print("Aviso: A biblioteca 'pandas' não está instalada. Os resultados em Excel não serão exibidos na tela.")

# --- IMPORTAÇÃO DO SEU SOLVER ---
try:
    from modelo_att_le_json import optimize_nurse_scheduling
except ImportError:
    def optimize_nurse_scheduling(caminho_json, pasta_saida):
        print("AVISO: Arquivo 'modelo_unificado.py' não encontrado. Simulação ativada.")

# --- CONFIGURAÇÃO INICIAL ---
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("Otimizador de Escalas de Enfermagem")
app.after(10, lambda: app.state('zoomed')) 

# --- VARIÁVEIS GLOBAIS ---
entrada_vars = {}
dados_enfermeiras = []
dados_demanda = []

# --- ESTRUTURA PRINCIPAL (FRAMES) ---
main_frame = ctk.CTkFrame(app)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)

left_frame = ctk.CTkFrame(main_frame, width=450)
left_frame.pack(side="left", fill="y", padx=10, pady=10)

right_tab_view = ctk.CTkTabview(main_frame)
right_tab_view.pack(side="right", fill="both", expand=True, padx=10, pady=10)

tab_json = right_tab_view.add("JSON (Input)")
tab_resultado = right_tab_view.add("Resultado (Escala)")

texto_resultado = ctk.CTkTextbox(tab_json, wrap="word", font=("Consolas", 14))
texto_resultado.pack(fill="both", expand=True)

resultado_sub_tabs = ctk.CTkTabview(tab_resultado)
resultado_sub_tabs.pack(fill="both", expand=True)
tab_enf_dia = resultado_sub_tabs.add("Escala por Enfermeira")
tab_dia_turno = resultado_sub_tabs.add("Cobertura")

# Botão de exportar PDF (fora das abas, no rodapé da aba Resultado)
btn_exportar_pdf = ctk.CTkButton(
    tab_resultado, text="📄 Exportar Resultados em PDF",
    command=lambda: exportar_pdf(),
    fg_color="#1565C0", hover_color="#0D47A1", height=32
)
btn_exportar_pdf.pack(side="bottom", fill="x", padx=5, pady=(5, 8))

# --- NOVA FUNÇÃO PARA SCROLL 2D PERFEITO ---
def criar_tabela_scroll_2d(parent):
    canvas = ctk.CTkCanvas(parent, bg="#f2f2f2", highlightthickness=0)
    scroll_y = ctk.CTkScrollbar(parent, orientation="vertical", command=canvas.yview)
    scroll_x = ctk.CTkScrollbar(parent, orientation="horizontal", command=canvas.xview)
    canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    scroll_y.pack(side="right", fill="y")
    scroll_x.pack(side="bottom", fill="x")
    canvas.pack(side="left", fill="both", expand=True)

    inner_frame = ctk.CTkFrame(canvas, fg_color="transparent")
    canvas.create_window((0, 0), window=inner_frame, anchor="nw")

    inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    
    def _bind_mouse(event):
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
    def _unbind_mouse(event):
        canvas.unbind_all("<MouseWheel>")
        
    canvas.bind("<Enter>", _bind_mouse)
    canvas.bind("<Leave>", _unbind_mouse)

    return inner_frame

frame_tabela_enf = criar_tabela_scroll_2d(tab_enf_dia)
frame_tabela_turno = criar_tabela_scroll_2d(tab_dia_turno)

# --- FUNÇÕES DE UTILIDADE ---
def mostrar_mensagem(titulo, mensagem):
    msg_box = ctk.CTkToplevel(app)
    msg_box.title(titulo)
    msg_box.geometry("400x180")
    msg_box.grab_set()
    ctk.CTkLabel(msg_box, text=mensagem, wraplength=350, justify="center").pack(pady=20, padx=20, fill="both", expand=True)
    ctk.CTkButton(msg_box, text="OK", command=msg_box.destroy).pack(pady=10)

def calcular_periodo(silencioso=True):
    try:
        data_ini_str = entrada_vars.get("data_inicio").get()
        data_fim_str = entrada_vars.get("data_fim").get()
        
        if not data_ini_str or not data_fim_str:
            return False

        data_ini = datetime.datetime.strptime(data_ini_str, "%d/%m/%Y")
        data_fi = datetime.datetime.strptime(data_fim_str, "%d/%m/%Y")
        
        if data_fi < data_ini:
            if not silencioso: mostrar_mensagem("Erro", "A data final não pode ser anterior à data inicial.")
            return False

        dias = (data_fi - data_ini).days + 1
        sd = [(i + 1) for i in range(dias) if (data_ini + datetime.timedelta(days=i)).weekday() == 6]
        
        entrada_vars["dias"] = dias
        entrada_vars["SD"] = sd
        entrada_vars["data_inicio_val"] = data_ini.date()
        entrada_vars["data_fim_val"] = data_fi.date()
        return True
    except Exception:
        return False

# --- GERAÇÃO DE JSON BLINDADA ---
def gerar_dados_json():
    def int_seguro(valor):
        try: return int(str(valor).strip())
        except (ValueError, TypeError, AttributeError): return 0

    try:
        if "dias" not in entrada_vars: return None
        
        demanda_por_turno = {f"turno_{i+1}": td for i, td in enumerate(dados_demanda)}
        
        dados_gerais = {
            "Num_enfermeiras": int_seguro(entrada_vars["n_enfermeiras"].get()),
            "Num_dias": entrada_vars["dias"],
            "Num_turnos": int_seguro(entrada_vars["turnos"].get()),
            "Max_dias_sem_folga": int_seguro(entrada_vars["M"].get()),
            "Min_folgas_domingo": int_seguro(entrada_vars["min_folga_domingo"].get()),
            "Max_viol_turn_extras": int_seguro(entrada_vars["Lmax"].get()),
            "Dem_enf_turno": demanda_por_turno,
            "domingos": entrada_vars["SD"]
        }
        
        enf_obj = {}
        for enf in dados_enfermeiras:
            f_idx = [i+1 for i,v in enumerate(enf["ferias"]) if v==1]
            p_idx = [i+1 for i,v in enumerate(enf["dias_folga"]) if v==1]
            enf_obj[enf["nome"]] = {
                "ferias": f_idx, "dias_pret_folga": p_idx,
                "num_min_folga": int_seguro(enf["min_folgas"]), 
                "tipo_func": int_seguro(enf["tipo"]),
                "dias_trab_antes_planejamento": int_seguro(enf["dias_antes"]),
                "ultimos_domingos_trabalhados": enf["LS2"],
                "fez_turno_extra_ultimo_dia": enf["LD"]
            }
        return {"dados_gerais": dados_gerais, "enfermeiras": enf_obj}
    except Exception as e: 
        print(f"Erro silencioso JSON: {e}")
        return None

def atualizar_resultado():
    dados = gerar_dados_json()
    texto_resultado.delete("1.0", "end")
    if dados: texto_resultado.insert("1.0", json.dumps(dados, indent=4))
    else: texto_resultado.insert("1.0", "Aguardando o preenchimento de todos os dados globais...")

# --- PREENCHEDOR DE TESTES ---
def preencher_dados_teste():
    """
    Instância de teste factível:
    - 28 dias (01/03 a 28/03/2026) → 4 domingos nos dias 1,8,15,22
    - 6 enfermeiras, 2 turnos
    - Demanda baixa (2 por turno) → folga coletiva fácil
    - Histórico de domingos zerado para evitar conflitos
    - Sem férias, mín. folgas conservador (4)
    - M=5, Lmax=3
    """
    global dados_enfermeiras, dados_demanda
    dados_enfermeiras.clear()
    dados_demanda.clear()

    # Período: 01/03/2026 a 28/03/2026 (28 dias, domingos nos dias 1,8,15,22)
    entrada_vars["data_inicio"].delete(0, "end")
    entrada_vars["data_inicio"].insert(0, "01/03/2026")
    entrada_vars["data_fim"].delete(0, "end")
    entrada_vars["data_fim"].insert(0, "28/03/2026")

    for c, v in [
        ("n_enfermeiras", "6"),
        ("turnos",        "2"),
        ("M",             "5"),
        ("min_folga_domingo", "1"),
        ("Lmax",          "3"),
    ]:
        entrada_vars[c].delete(0, "end")
        entrada_vars[c].insert(0, v)

    calcular_periodo(silencioso=True)

    # Demanda: 2 enfermeiras por turno por dia (bem abaixo da capacidade de 6)
    dados_demanda = [
        [2] * 28,   # turno 1
        [2] * 28,   # turno 2
    ]

    # 6 enfermeiras sem histórico conflitante
    # LS2 = [0,0] para todas → nenhuma trabalhou nos últimos 2 domingos
    # LD  = 0     → nenhuma fez turno extra no último dia do mês anterior
    # dias_antes  = 0 → nenhuma vem de sequência de trabalho
    # min_folgas  = 4 → folgam ~14% dos dias (bem viável em 28 dias)
    dados_enfermeiras.extend([
        {
            "nome": "Ana",      "tipo": 1, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
        {
            "nome": "Beatriz",  "tipo": 1, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
        {
            "nome": "Carlos",   "tipo": 0, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
        {
            "nome": "Diana",    "tipo": 0, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
        {
            "nome": "Eduardo",  "tipo": 1, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
        {
            "nome": "Fernanda", "tipo": 0, "dias_antes": 0, "min_folgas": 4,
            "LS2": [0, 0], "LD": 0,
            "ferias": [0]*28, "dias_folga": [0]*28,
        },
    ])

    atualizar_lista_ui()
    atualizar_resultado()

# --- INTERFACE: CAMPOS GLOBAIS ---
def criar_campos_globais():
    def triggers_reais(*args):
        if calcular_periodo(silencioso=True): atualizar_resultado()

    def abrir_calendario(campo_destino):
        popup = Toplevel(app)
        popup.title("Selecionar Data")
        popup.geometry("300x330")
        popup.grab_set()

        cal_kwargs = {'selectmode': 'day', 'date_pattern': 'dd/mm/yyyy', 'locale': 'pt_BR'}
        try:
            data_dt = datetime.datetime.strptime(campo_destino.get(), "%d/%m/%Y")
            cal_kwargs.update({'year': data_dt.year, 'month': data_dt.month, 'day': data_dt.day})
        except: pass

        cal = Calendar(popup, **cal_kwargs)
        cal.pack(pady=10)

        def selecionar():
            campo_destino.delete(0, "end")
            campo_destino.insert(0, cal.get_date())
            popup.destroy()
            if calcular_periodo(silencioso=True): atualizar_resultado()

        ctk.CTkButton(popup, text="Confirmar", command=selecionar).pack(pady=10)

    campos_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
    campos_frame.pack(fill="x", pady=5)

    LARGURA_LABEL = 170

    for label_text, key in [("Data Inicial:", "data_inicio"), ("Data Final:", "data_fim")]:
        linha = ctk.CTkFrame(campos_frame, fg_color="transparent")
        linha.pack(anchor="w", pady=5, fill="x")
        ctk.CTkLabel(linha, text=label_text, width=LARGURA_LABEL, anchor="w").pack(side="left", padx=5)
        
        sv = ctk.StringVar()
        sv.trace_add("write", triggers_reais)
        ent = ctk.CTkEntry(linha, width=110, textvariable=sv)
        ent.pack(side="left", padx=2)
        
        ctk.CTkButton(linha, text="📅", width=30, command=lambda e=ent: abrir_calendario(e)).pack(side="left", padx=5)
        entrada_vars[key] = ent

    campos = [("n_enfermeiras", "N° Enfermeiras"), ("turnos", "N° Turnos"), ("M", "Máx. dias consecutivos"), 
              ("min_folga_domingo", "Mín. folgas domingo"), ("Lmax", "Máx. violações turno-extra")]

    for var, texto in campos:
        linha = ctk.CTkFrame(campos_frame, fg_color="transparent")
        linha.pack(anchor="w", pady=3, fill="x")
        ctk.CTkLabel(linha, text=texto, width=LARGURA_LABEL, anchor="w").pack(side="left", padx=5)
        sv = ctk.StringVar()
        sv.trace_add("write", triggers_reais)
        entrada = ctk.CTkEntry(linha, width=110, textvariable=sv)
        entrada.pack(side="left", padx=2)
        entrada_vars[var] = entrada

# --- INTERFACE: DEMANDA ---
def abrir_popup_demanda():
    if not calcular_periodo(silencioso=False): return
    dias = entrada_vars["dias"]
    try:
        turnos = int(entrada_vars["turnos"].get())
        if turnos <= 0: raise ValueError
    except:
        mostrar_mensagem("Erro", "Insira um número de turnos válido (maior que 0).")
        return

    largura_necessaria = (dias * 37) + 120
    limite_largura = app.winfo_screenwidth() * 0.7 
    precisa_scroll_h = largura_necessaria > limite_largura
    largura_final = max(min(largura_necessaria, limite_largura), 450)
    altura_final = max((turnos * 48) + 120, 250) 

    popup = ctk.CTkToplevel(app)
    popup.title("Demanda Diária por Turno")
    popup.geometry(f"{int(largura_final)}x{int(altura_final)}")
    popup.grab_set()

    def validar_entrada(event, campo):
        if not campo.get().isdigit() and campo.get() != "": campo.configure(border_color="red", border_width=2)
        else: campo.configure(border_color=["#979da2", "#565b5e"], border_width=1)

    bottom_frame = ctk.CTkFrame(popup, fg_color="transparent")
    bottom_frame.pack(side="bottom", fill="x", pady=10)

    main_container = ctk.CTkFrame(popup, fg_color="transparent")
    main_container.pack(fill="both", expand=True, padx=10, pady=5)

    if precisa_scroll_h:
        content_wrapper = ctk.CTkScrollableFrame(main_container, orientation="horizontal", fg_color="transparent", height=max(altura_final-100, 100))
        content_wrapper.pack(fill="both", expand=True)
    else:
        content_wrapper = ctk.CTkFrame(main_container, fg_color="transparent")
        content_wrapper.pack(expand=True)
    
    entradas = []
    for s in range(turnos):
        linha_entradas = []
        subframe = ctk.CTkFrame(content_wrapper, fg_color="transparent") 
        subframe.pack(pady=2, fill="x", anchor="w")
        ctk.CTkLabel(subframe, text=f"Turno {s+1}:", width=80, font=("", 12, "bold"), anchor="w").pack(side="left", padx=(5, 10))
        
        for d in range(dias):
            entry = ctk.CTkEntry(subframe, width=35)
            if s < len(dados_demanda) and d < len(dados_demanda[s]): entry.insert(0, str(dados_demanda[s][d]))
            else: entry.insert(0, "0")
            entry.bind("<KeyRelease>", lambda event, e=entry: validar_entrada(event, e))
            entry.pack(side="left", padx=1)
            linha_entradas.append(entry)
        entradas.append(linha_entradas)

    def salvar_demanda():
        global dados_demanda
        novos_dados, dados_validos = [], True
        for linha in entradas:
            valores_linha = []
            for e in linha:
                if e.get().isdigit(): valores_linha.append(int(e.get()))
                else: e.configure(border_color="red", border_width=2); dados_validos = False
            novos_dados.append(valores_linha)
        if not dados_validos: mostrar_mensagem("Erro", "Corrija os campos em vermelho."); return
        dados_demanda = novos_dados
        atualizar_resultado()
        popup.destroy()

    ctk.CTkButton(bottom_frame, text="Salvar Demanda", command=salvar_demanda, width=180, height=35).pack()

# --- INTERFACE: ENFERMEIRAS ---
def atualizar_lista_ui():
    for widget in painel_enfermeiras.winfo_children(): widget.destroy()
    for index, enf in enumerate(dados_enfermeiras):
        f = ctk.CTkFrame(painel_enfermeiras)
        f.pack(fill="x", pady=2, padx=2)
        ctk.CTkLabel(f, text=enf.get("nome", f"Enf {index+1}")).pack(side="left", padx=10)
        ctk.CTkButton(f, text="Remover", width=60, fg_color="red", command=lambda i=index: [dados_enfermeiras.pop(i), atualizar_lista_ui(), atualizar_resultado()]).pack(side="right", padx=5)
        ctk.CTkButton(f, text="Editar", width=60, command=lambda i=index: abrir_popup_enfermeira('editar', i)).pack(side="right", padx=5)

def abrir_popup_enfermeira(modo='adicionar', index=None):
    if not calcular_periodo(silencioso=False): return
    dados_atuais = dados_enfermeiras[index] if modo == 'editar' and index is not None else {}
    
    try:
        total_permitido = int(entrada_vars["n_enfermeiras"].get() or 0)
        if modo == 'adicionar' and len(dados_enfermeiras) >= total_permitido:
            mostrar_mensagem("Limite", f"Limite de {total_permitido} atingido.")
            return
    except: pass

    popup = ctk.CTkToplevel(app)
    popup.title("Enfermeira")
    popup.geometry("600x680")
    popup.grab_set()

    def validar_campo(event, widget):
        if not widget.get().isdigit() and widget.get() != "": widget.configure(border_color="red", border_width=2)
        else: widget.configure(border_color=["#979da2", "#565b5e"], border_width=1)

    data_ini_val, dias_escala = entrada_vars["data_inicio_val"], entrada_vars["dias"]
    dia_ant = data_ini_val - datetime.timedelta(days=1)
    while dia_ant.weekday() != 6: dia_ant -= datetime.timedelta(days=1)
    
    var_p = ctk.IntVar(value=dados_atuais.get("LS2", [0,0])[0])
    var_u = ctk.IntVar(value=dados_atuais.get("LS2", [0,0])[1])

    ctk.CTkLabel(popup, text="Nome da Enfermeira:", font=("", 12, "bold")).pack(pady=(10,2))
    entry_nome = ctk.CTkEntry(popup, width=500)
    entry_nome.pack()
    entry_nome.insert(0, dados_atuais.get("nome", ""))

    ferias_sel = list(dados_atuais.get("ferias", [0] * dias_escala))
    folgas_sel = list(dados_atuais.get("dias_folga", [0] * dias_escala))

    lbl_ferias = ctk.CTkLabel(popup, text="", wraplength=580)
    lbl_ferias.pack(pady=2)
    lbl_folgas = ctk.CTkLabel(popup, text="", wraplength=580)
    lbl_folgas.pack(pady=2)

    def atualizar_labels():
        lbl_ferias.configure(text=f"Férias: {', '.join((data_ini_val + datetime.timedelta(days=i)).strftime('%d/%m') for i, v in enumerate(ferias_sel) if v == 1) or 'Nenhuma'}")
        lbl_folgas.configure(text=f"Folgas: {', '.join((data_ini_val + datetime.timedelta(days=i)).strftime('%d/%m') for i, v in enumerate(folgas_sel) if v == 1) or 'Nenhuma'}")

    def abrir_gerenciador():
        cal_win = Toplevel(popup)
        cal_win.title("Férias e Folgas")
        cal_win.geometry("450x550")
        cal_win.grab_set()

        ctk.CTkLabel(cal_win, text="1. Escolha o Modo:", font=("", 12, "bold")).pack(pady=(10, 5))
        modo_var = ctk.StringVar(value="Férias")
        ctk.CTkSegmentedButton(cal_win, values=["Férias", "Folgas"], variable=modo_var).pack(pady=5)
        
        cal = Calendar(cal_win, selectmode='day', date_pattern='dd/mm/yyyy', mindate=data_ini_val, maxdate=data_ini_val + datetime.timedelta(days=dias_escala - 1))
        cal.pack(pady=10, fill="both", expand=True, padx=20)

        cal.tag_config('ferias', background='#d9534f', foreground='white')
        cal.tag_config('folgas', background='#5cb85c', foreground='white')
        cal.tag_config('conflito', background='#f0ad4e', foreground='white')

        def colorir():
            cal.calevent_remove('all')
            for i in range(dias_escala):
                d = data_ini_val + datetime.timedelta(days=i)
                if ferias_sel[i] == 1 and folgas_sel[i] == 1: cal.calevent_create(d, "C", "conflito")
                elif ferias_sel[i] == 1: cal.calevent_create(d, "FE", "ferias")
                elif folgas_sel[i] == 1: cal.calevent_create(d, "FO", "folgas")

        colorir()

        def alternar():
            try:
                idx = (datetime.datetime.strptime(cal.get_date(), "%d/%m/%Y").date() - data_ini_val).days
                if modo_var.get() == "Férias": ferias_sel[idx] = 1 if ferias_sel[idx] == 0 else 0
                else: folgas_sel[idx] = 1 if folgas_sel[idx] == 0 else 0
                colorir()
                atualizar_labels()
            except: pass

        ctk.CTkButton(cal_win, text="🔄 Alternar Dia", command=alternar).pack(pady=10)
        ctk.CTkButton(cal_win, text="Concluído", command=cal_win.destroy, fg_color="#2C8C3C").pack(pady=(0, 15))

    atualizar_labels()
    ctk.CTkButton(popup, text="📅 Gerenciar Férias e Folgas", command=abrir_gerenciador, width=250).pack(pady=10)

    f_dom = ctk.CTkFrame(popup)
    f_dom.pack(pady=10, padx=10, fill="x")
    ctk.CTkLabel(f_dom, text="Domingos Trabalhados:", font=("", 12, "bold")).pack(anchor="w")
    ctk.CTkCheckBox(f_dom, text=f"Penúltimo ({(dia_ant - datetime.timedelta(days=7)).strftime('%d/%m/%Y')})", variable=var_p).pack(anchor="w", pady=5)
    ctk.CTkCheckBox(f_dom, text=f"Último ({dia_ant.strftime('%d/%m/%Y')})", variable=var_u).pack(anchor="w", pady=5)
    
    entradas = {}
    for key, (label, val_padrao) in {"tipo": ("Tipo (0/1)", dados_atuais.get("tipo", "0")), "dias_antes": ("Dias antes", dados_atuais.get("dias_antes", "0")), "min_folgas": ("Mín Folgas", dados_atuais.get("min_folgas", "2"))}.items():
        ctk.CTkLabel(popup, text=label).pack()
        ent = ctk.CTkEntry(popup, width=500)
        ent.pack(pady=2)
        ent.insert(0, str(val_padrao))
        ent.bind("<KeyRelease>", lambda event, w=ent: validar_campo(event, w))
        entradas[key] = ent

    var_ld = ctk.IntVar(value=dados_atuais.get("LD", 0))
    ctk.CTkCheckBox(popup, text="Turno extra no último dia do mês anterior?", variable=var_ld).pack(anchor="w", pady=10)

    def salvar():
        if not entry_nome.get().strip(): mostrar_mensagem("Erro", "Nome vazio."); return
        if not all(entradas[k].get().isdigit() for k in entradas): mostrar_mensagem("Erro", "Campos vermelhos inválidos."); return
        
        d = {"nome": entry_nome.get(), "ferias": ferias_sel, "dias_folga": folgas_sel, "tipo": int(entradas["tipo"].get()), "dias_antes": int(entradas["dias_antes"].get()), "LS2": [var_p.get(), var_u.get()], "LD": var_ld.get(), "min_folgas": int(entradas["min_folgas"].get())}
        if modo == 'adicionar': dados_enfermeiras.append(d)
        else: dados_enfermeiras[index] = d
        popup.destroy(); atualizar_lista_ui(); atualizar_resultado()

    ctk.CTkButton(popup, text="Salvar", command=salvar, fg_color="#2C8C3C").pack(pady=15)

# --- EXIBIÇÃO EXCEL ---
def exibir_resultados_na_tela(pasta_saida):
    if not pd: return
    try:
        arquivos = sorted([f for f in os.listdir(pasta_saida) if f.endswith('_Pivot.xlsx') and not f.startswith('~')], 
                          key=lambda x: os.path.getmtime(os.path.join(pasta_saida, x)), reverse=True)
        
        if not arquivos:
            mostrar_mensagem("Aviso", "Nenhum arquivo '_Pivot.xlsx' encontrado na pasta.")
            return

        caminho_excel = os.path.join(pasta_saida, arquivos[0])
        df_original = pd.read_excel(caminho_excel)
        
        for w in frame_tabela_enf.winfo_children() + frame_tabela_turno.winfo_children(): 
            w.destroy()

        construir_tabela_ctk(frame_tabela_enf, df_original, is_cobertura=False)

        colunas_dias = list(df_original.columns)[2:] 
        turnos_unicos = set()
        for col in colunas_dias:
            for val in df_original[col]:
                val_str = str(val).strip()
                if val_str and val_str != '-' and val_str != 'nan':
                    partes = [p.strip() for p in val_str.split(',')]
                    turnos_unicos.update(partes)
        
        turnos_unicos = sorted(list(turnos_unicos))

        dados_cobertura = []
        for t in turnos_unicos:
            linha_turno = {"Turno": f"Turno {t}"}
            for col_dia in colunas_dias:
                enfermeiras_no_turno = []
                for index, row in df_original.iterrows():
                    val_str = str(row[col_dia]).strip()
                    if val_str and val_str != '-' and val_str != 'nan':
                        turnos_trabalhados = [p.strip() for p in val_str.split(',')]
                        if t in turnos_trabalhados:
                            enfermeiras_no_turno.append(str(row.iloc[0]))
                
                linha_turno[col_dia] = "\n".join(enfermeiras_no_turno) if enfermeiras_no_turno else "-"
            dados_cobertura.append(linha_turno)

        df_cobertura = pd.DataFrame(dados_cobertura)
        construir_tabela_ctk(frame_tabela_turno, df_cobertura, is_cobertura=True)
        right_tab_view.set("Resultado (Escala)")
        
    except Exception as e: 
        mostrar_mensagem("Erro Display", f"Erro ao processar a planilha:\n{e}")

def construir_tabela_ctk(container, df, is_cobertura=False):
    df = df.fillna("-") 
    colunas = list(df.columns)
    
    for c_idx, col in enumerate(colunas):
        if is_cobertura: largura = 100 if c_idx == 0 else 180
        else: largura = 130 if c_idx == 0 else (70 if c_idx == 1 else 50)
            
        ctk.CTkLabel(
            container, text=str(col), font=("", 12, "bold"), 
            fg_color="#0B579A", text_color="white", corner_radius=2, width=largura
        ).grid(row=0, column=c_idx, padx=1, pady=1, sticky="nsew")
        
    for r_idx, row in df.iterrows():
        for c_idx, col in enumerate(colunas):
            val = str(row[col]).strip()
            if val == "nan": val = "-"
            
            cor_fundo = "transparent"
            cor_texto = "black"

            if val == "-":
                cor_fundo = "white"
                cor_texto = "#b3b3b3"
            else:
                if c_idx > 0 and (is_cobertura or any(char.isdigit() for char in val)):
                    cor_fundo = "#d4edda"
                    cor_texto = "#155724"
                elif c_idx == 0 or c_idx == 1:
                    cor_fundo = "white"

            if is_cobertura: 
                largura = 100 if c_idx == 0 else 180
                altura = 90 if c_idx > 0 else 30
            else: 
                largura = 130 if c_idx == 0 else (70 if c_idx == 1 else 50)
                altura = 28

            ctk.CTkLabel(
                container, text=val, fg_color=cor_fundo, text_color=cor_texto, 
                corner_radius=2, width=largura, height=altura
            ).grid(row=r_idx+1, column=c_idx, padx=1, pady=1, sticky="nsew")
            
# --- MONTAGEM PAINEL ESQUERDO ---
criar_campos_globais()
ctk.CTkButton(left_frame, text="Inserir Demanda", command=abrir_popup_demanda).pack(pady=5, fill="x", padx=5)
ctk.CTkButton(left_frame, text="Adicionar Enfermeira", command=abrir_popup_enfermeira).pack(pady=5, fill="x", padx=5)

ctk.CTkButton(left_frame, text="🧪 Injetar Dados de Teste", command=preencher_dados_teste, fg_color="#B8860B", hover_color="#DAA520").pack(pady=10, fill="x", padx=5)

ctk.CTkLabel(left_frame, text="Enfermeiras Adicionadas:", font=("", 12, "bold")).pack(pady=(10, 0))

# --- EXPORTAÇÃO PDF ---
def exportar_pdf():
    if not PILLOW_OK:
        mostrar_mensagem("Erro", "Pillow não está instalado.\nRode: pip install pillow")
        return

    caminho = filedialog.asksaveasfilename(
        defaultextension=".pdf",
        filetypes=[("PDF", "*.pdf")],
        title="Salvar PDF de Resultados"
    )
    if not caminho:
        return

    app.update_idletasks()
    imagens = []

    for aba, nome in [(tab_enf_dia, "Escala por Enfermeira"), (tab_dia_turno, "Cobertura")]:
        # Garante que a aba está visível para captura correta
        resultado_sub_tabs.set(nome)
        app.update_idletasks()
        app.update()

        # Coordenadas absolutas da aba na tela
        x = aba.winfo_rootx()
        y = aba.winfo_rooty()
        w = aba.winfo_width()
        h = aba.winfo_height()

        if w < 10 or h < 10:
            mostrar_mensagem("Aviso", f"Aba '{nome}' está vazia ou não foi renderizada.")
            return

        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        imagens.append(img)

    if not imagens:
        return

    # Salva como PDF: primeira imagem abre o arquivo, as demais são append_images
    imagens[0].save(
        caminho,
        format="PDF",
        save_all=True,
        append_images=imagens[1:]
    )
    mostrar_mensagem("PDF Exportado", f"Arquivo salvo em:\n{caminho}")

# --- SPINNER DE OTIMIZAÇÃO ---
def abrir_spinner():
    spinner = ctk.CTkToplevel(app)
    spinner.title("Aguarde")
    spinner.geometry("300x140")
    spinner.resizable(False, False)
    spinner.grab_set()
    spinner.protocol("WM_DELETE_WINDOW", lambda: None)

    app.update_idletasks()
    x = app.winfo_x() + (app.winfo_width() // 2) - 150
    y = app.winfo_y() + (app.winfo_height() // 2) - 70
    spinner.geometry(f"300x140+{x}+{y}")

    lbl_texto = ctk.CTkLabel(spinner, text="⏳ Otimizando.", font=("", 14, "bold"))
    lbl_texto.pack(pady=(30, 10))
    ctk.CTkLabel(spinner, text="O solver está processando a escala.", font=("", 11), text_color="gray").pack()

    pontos = ["⏳ Otimizando.", "⏳ Otimizando..", "⏳ Otimizando..."]
    estado = [0]

    def animar():
        if spinner.winfo_exists():
            lbl_texto.configure(text=pontos[estado[0] % 3])
            estado[0] += 1
            spinner.after(500, animar)

    animar()
    return spinner

# --- EXECUÇÃO REAL COM TEMPFILE + THREADING ---
def executar_solver_real():
    pasta_saida = entrada_pasta.get()
    if not os.path.isdir(pasta_saida):
        mostrar_mensagem("Erro", "Selecione uma pasta válida.")
        return

    dados = gerar_dados_json()
    if not dados:
        mostrar_mensagem("Erro", "Dados incompletos.")
        return

    tmp = os.path.join(tempfile.gettempdir(), f"escala_{datetime.datetime.now().strftime('%H%M%S')}.json")
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dados, f, indent=4)

    btn_executar.configure(state="disabled", text="Otimizando...")
    spinner = abrir_spinner()
    resultado = {"erro": None}

    def rodar_solver():
        try:
            optimize_nurse_scheduling(tmp, pasta_saida)
        except Exception as e:
            resultado["erro"] = str(e)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
            app.event_generate("<<SolverConcluido>>")

    def ao_concluir(event):
        try:
            spinner.destroy()
        except Exception:
            pass
        btn_executar.configure(state="normal", text="Executar Solver e Mostrar Resultados")
        if resultado["erro"]:
            mostrar_mensagem("Erro Solver", resultado["erro"])
        else:
            exibir_resultados_na_tela(pasta_saida)

    app.bind("<<SolverConcluido>>", ao_concluir)
    threading.Thread(target=rodar_solver, daemon=True).start()

btn_executar = ctk.CTkButton(left_frame, text="Executar Solver e Mostrar Resultados", command=executar_solver_real, height=40, fg_color="#2C8C3C", hover_color="#1e5c29")
btn_executar.pack(side="bottom", pady=(10, 15), fill="x", padx=5)

f_solver = ctk.CTkFrame(left_frame, fg_color="transparent")
f_solver.pack(side="bottom", fill="x", padx=5)
ctk.CTkLabel(f_solver, text="Pasta para Resultado:", font=("", 12, "bold")).pack(pady=(0, 2))
f_pasta = ctk.CTkFrame(f_solver, fg_color="transparent")
f_pasta.pack(fill="x")
entrada_pasta = ctk.CTkEntry(f_pasta)
entrada_pasta.pack(side="left", expand=True, padx=(0, 5))
ctk.CTkButton(f_pasta, text="📁", width=40, command=lambda: [entrada_pasta.delete(0, "end"), entrada_pasta.insert(0, filedialog.askdirectory())]).pack(side="left")

painel_enfermeiras = ctk.CTkScrollableFrame(left_frame)
painel_enfermeiras.pack(side="top", fill="both", expand=True, padx=5, pady=5)

app.mainloop()