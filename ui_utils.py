# Funções auxiliares para a interface gráfica, como abrir popups, 
# validar campos, calcular o período entre as datas, etc.


import customtkinter as ctk
from tkinter import filedialog, Toplevel
import json
import datetime
from flask import app
from tkcalendar import Calendar
import os
import tempfile
import threading
from json_parser import *

def triggers_reais(*args):
    a = 10
        #if calcular_periodo(silencioso=True): atualizar_resultado()

# Abre o calendário para selecionar uma data e preenche o campo de destino com a data selecionada
def abrir_calendario(dic_ui_widgets, dic_ui_data, campo_destino):
    popup = Toplevel(dic_ui_widgets["widgets"]["app"])
    popup.title("Selecionar Data")
    popup.geometry("300x330")
    popup.grab_set()

    cal_kwargs = {'selectmode': 'day', 'date_pattern': 'dd/mm/yyyy', 'locale': 'pt_BR'}
    try:
        data_dt = datetime.datetime.strptime(campo_destino.get(), "%d/%m/%Y")
        cal_kwargs.update({'year': data_dt.year, 'month': data_dt.month, 'day': data_dt.day})
    except: pass

    cal = Calendar(popup, **cal_kwargs)
    cal.pack(pady = 10)

    def selecionar():
        campo_destino.delete(0, "end")
        #campo_destino.set(cal.get_date())
        campo_destino.insert(0, cal.get_date())
        popup.destroy()

    ctk.CTkButton(popup, text = "Confirmar", command=selecionar).pack(pady = 10)

def abrir_popup_demanda(dic_ui_widgets, dic_ui_data):
    

    # Verifica se os criterios são atendidos e coleta os dados
    if not check_criterios_demanda(dic_ui_widgets): return
    preenche_dados_demanda(dic_ui_widgets, dic_ui_data)

    
    turnos = dic_ui_data["Num_turnos"]
    dias   = dic_ui_data["dias"]

    largura_necessaria = (dias * 37) + 120
    limite_largura     = dic_ui_widgets["widgets"]["app"].winfo_screenwidth() * 0.7 
    precisa_scroll_h   = largura_necessaria > limite_largura
    largura_final      = max(min(largura_necessaria, limite_largura), 450)
    altura_final       = max((turnos * 48) + 120, 250) 

    popup = ctk.CTkToplevel(dic_ui_widgets["widgets"]["app"])
    popup.title("Demanda Diária por Turno")
    popup.geometry(f"{int(largura_final)}x{int(altura_final)}")
    popup.grab_set()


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
            if s < len(dic_ui_data["dados_demanda"]) and d < len(dic_ui_data["dados_demanda"][s]): entry.insert(0, str(dic_ui_data["dados_demanda"][s][d]))
            else: entry.insert(0, "0")
            entry.bind("<KeyRelease>", lambda event, e=entry: validar_entrada_demandas(event, e))
            entry.pack(side="left", padx=1)
            linha_entradas.append(entry)
        entradas.append(linha_entradas)
    
    ctk.CTkButton(bottom_frame, text="Salvar Demanda", command=lambda: salvar_demanda(dic_ui_widgets, dic_ui_data, entradas, popup), width=180, height=35).pack()

def abrir_popup_enfermeira(dic_ui_widgets, dic_ui_data, modo = 'adicionar', index = None):
    
    # Verifica se os criterios são atendidos
    if not check_criterios_enfermeira(dic_ui_widgets, dic_ui_data): return
    if not calcular_periodo(dic_ui_widgets, dic_ui_data, silencioso=True): return
    
    # Preenche o número de enfermeiras
    dic_ui_data["n_enfermeiras"] = int(dic_ui_widgets["widgets"]["in_n_enfermeiras"].get())

    dados_atuais = dic_ui_data["dados_enfermeiras"][index] if modo == 'editar' and index is not None else {}
    
    try:
        total_permitido = int(dic_ui_data["n_enfermeiras"] or 0)
        if modo == 'adicionar' and len(dic_ui_data["dados_enfermeiras"]) >= total_permitido:
            mostrar_mensagem(dic_ui_widgets,"Limite", f"Limite de {total_permitido} atingido.")
            return
    except: pass
    
    popup = ctk.CTkToplevel(dic_ui_widgets["widgets"]["app"])
    popup.title("Enfermeira")
    popup.geometry("600x680")
    popup.grab_set()

    
    def validar_campo(event, widget):
        if not widget.get().isdigit() and widget.get() != "": widget.configure(border_color="red", border_width=2)
        else: widget.configure(border_color=["#979da2", "#565b5e"], border_width=1)

    data_ini_val, dias_escala = dic_ui_data["data_inicio_val"], dic_ui_data["dias"]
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
    
    def salvar(dic_ui_data):
        if not entry_nome.get().strip(): mostrar_mensagem(dic_ui_widgets,"Erro", "Nome vazio."); return
        if not all(entradas[k].get().isdigit() for k in entradas): mostrar_mensagem(dic_ui_widgets,"Erro", "Campos vermelhos inválidos."); return
        
        d = {"nome": entry_nome.get(), 
             "ferias": ferias_sel, 
             "dias_folga": folgas_sel, 
             "tipo": int(entradas["tipo"].get()), 
             "dias_antes": int(entradas["dias_antes"].get()), 
             "LS2": [var_p.get(), var_u.get()], "LD": var_ld.get(), 
             "min_folgas": int(entradas["min_folgas"].get())
            }
        if modo == 'adicionar': dic_ui_data["dados_enfermeiras"].append(d)
        else: dic_ui_data["dados_enfermeiras"][index] = d
        popup.destroy()
        atualizar_lista_ui(dic_ui_widgets, dic_ui_data)
        atualiza_painel_json(dic_ui_widgets, dic_ui_data)

    ctk.CTkButton(popup, text="Salvar", command = lambda: salvar(dic_ui_data), fg_color="#2C8C3C").pack(pady=15)

def atualizar_lista_ui(dic_ui_widgets, dic_ui_data):
    for widget in dic_ui_widgets["widgets"]["painel_enfermeiras"].winfo_children(): widget.destroy()
    for index, enf in enumerate(dic_ui_data["dados_enfermeiras"]):
        f = ctk.CTkFrame(dic_ui_widgets["widgets"]["painel_enfermeiras"])
        f.pack(fill="x", pady=2, padx=2)
        ctk.CTkLabel(f, text=enf.get("nome", f"Enf {index+1}")).pack(side="left", padx=10)
        ctk.CTkButton(f, text="Remover", width=60, fg_color="red", command=lambda i=index: [dic_ui_data["dados_enfermeiras"].pop(i), atualizar_lista_ui(dic_ui_widgets, dic_ui_data), atualiza_painel_json(dic_ui_widgets, dic_ui_data)]).pack(side="right", padx=5)
        ctk.CTkButton(f, text="Editar", width=60, command=lambda i=index: abrir_popup_enfermeira(dic_ui_widgets, dic_ui_data,'editar', i)).pack(side="right", padx=5)

def salvar_demanda(dic_ui_widgets,dic_ui_data,entradas, popup):
    novos_dados, dados_validos = [], True
    for linha in entradas:
        valores_linha = []
        for e in linha:
            if e.get().isdigit(): valores_linha.append(int(e.get()))
            else: e.configure(border_color="red", border_width=2); dados_validos = False
        novos_dados.append(valores_linha)
    if not dados_validos: mostrar_mensagem(dic_ui_widgets,"Erro", "Corrija os campos em vermelho."); return
    dic_ui_data["dados_demanda"] = novos_dados
    atualiza_painel_json(dic_ui_widgets, dic_ui_data)
    popup.destroy()  

def calcular_periodo(dic_ui_widgets, dic_ui_data, silencioso=True):
    
        # Chaves dic input
        # "in_data_inicio", "in_data_fim"
        # "in_n_enfermeiras", 
        # "in_turnos"
        # "in_M"
        # "in_min_folga_domingo"
        # "in_Lmax"

    try:
        data_ini_str = dic_ui_widgets["widgets"].get("in_data_inicio").get()
        data_fim_str = dic_ui_widgets["widgets"].get("in_data_fim").get()

        if not data_ini_str or not data_fim_str:
            mostrar_mensagem(dic_ui_widgets,"Erro", "Preencha as datas de início e fim para inserir a demanda.")
            return False

        data_ini = datetime.datetime.strptime(data_ini_str, "%d/%m/%Y")
        data_fi = datetime.datetime.strptime(data_fim_str, "%d/%m/%Y")
        
        if data_fi < data_ini:
            if not silencioso: mostrar_mensagem(dic_ui_widgets,"Erro", "A data final não pode ser anterior à data inicial.")
            return False

        dias = (data_fi - data_ini).days + 1
        sd = [(i + 1) for i in range(dias) if (data_ini + datetime.timedelta(days=i)).weekday() == 6]
        
        dic_ui_data["dias"]            = dias
        dic_ui_data["SD"]               = sd
        dic_ui_data["data_inicio_val"]  = data_ini.date()
        dic_ui_data["data_fim_val"]     = data_fi.date()
        return True
    except Exception:
        return False
    
def mostrar_mensagem(dic_ui_widgets, titulo, mensagem):
    msg_box = ctk.CTkToplevel(dic_ui_widgets["widgets"]["app"])
    msg_box.title(titulo)
    msg_box.geometry("400x180")
    msg_box.grab_set()
    ctk.CTkLabel(msg_box, text=mensagem, wraplength=350, justify="center").pack(pady=20, padx=20, fill="both", expand=True)
    ctk.CTkButton(msg_box, text="OK", command=msg_box.destroy).pack(pady=10)

def validar_entrada_demandas(event, campo):
    if not campo.get().isdigit() and campo.get() != "": campo.configure(border_color="red", border_width=2)
    else: campo.configure(border_color=["#979da2", "#565b5e"], border_width=1)

def check_criterios_demanda(dic_ui_widgets):
    # Verifica se os campos para inserir a demanda estão preenchidos 
    # corretamente antes de permitir o acesso ao popup de demanda
    try:

        data_ini_str = dic_ui_widgets["widgets"].get("in_data_inicio").get()
        data_fim_str = dic_ui_widgets["widgets"].get("in_data_fim").get()

        # Preenchimento dos campos de datas
        if not data_ini_str or not data_fim_str:
            mostrar_mensagem(dic_ui_widgets,"Erro", "Preencha as datas de início e fim para inserir a demanda.")
            return False
        
        # Formato das datas
        if(check_data(data_ini_str) == False or check_data(data_fim_str) == False):
            mostrar_mensagem(dic_ui_widgets,"Erro", "Formato de data inválido. Use dd/mm/aaaa.")
            return False
        
        data_ini = datetime.datetime.strptime(data_ini_str, "%d/%m/%Y")
        data_fi  = datetime.datetime.strptime(data_fim_str, "%d/%m/%Y")

        # Datas coerentes        
        if data_fi < data_ini:
            mostrar_mensagem(dic_ui_widgets,"Erro", "A data final não pode ser anterior à data inicial.")
            return False       

        # Turno existe
        turnos = dic_ui_widgets["widgets"]["in_turnos"].get()
        if not turnos:
            mostrar_mensagem(dic_ui_widgets, "Erro", "Informe o número de turnos.")
            return False

        if int(turnos) <= 0:
            mostrar_mensagem(dic_ui_widgets,"Erro", "Insira um número de turnos válido (maior que 0).")
            return False

        return True
    except Exception:
        return False

def check_data(texto):
    try:
        datetime.datetime.strptime(texto, "%d/%m/%Y")
        return True
    except ValueError:
        return False 

def check_inteiro(texto):
    return texto == "" or texto.isdigit()

def check_criterios_enfermeira(dic_ui_widgets, dic_ui_data):
    # Verifica se os campos para inserir uma enfermeira estão preenchidos 
    # corretamente antes de permitir o acesso ao popup de enfermeira
    try:
        n_enfermeiras = dic_ui_widgets["widgets"]["in_n_enfermeiras"].get()

        # Valor não preenchido
        if not n_enfermeiras:
            mostrar_mensagem(dic_ui_widgets,"Erro", "Informe o número de enfermeiras.")
            return False
        
        # Valor negativo ou zero
        if int(n_enfermeiras) <= 0:
            mostrar_mensagem(dic_ui_widgets,"Erro", "Insira um número de enfermeiras válido (maior que 0).")
            return False

        return True
    except Exception:
        return False

def preenche_dados_demanda(dic_ui_widgets, dic_ui_data):
    # Preenche os dados necessários para inputar a 
    # demanda (já foi verificado se estão corretos no check_criterios_demanda) e abre o popup de demanda
    
    data_ini_str = dic_ui_widgets["widgets"].get("in_data_inicio").get()
    data_fim_str = dic_ui_widgets["widgets"].get("in_data_fim").get()
    
    data_ini = datetime.datetime.strptime(data_ini_str, "%d/%m/%Y")
    data_fi  = datetime.datetime.strptime(data_fim_str, "%d/%m/%Y")
    
    dias = (data_fi - data_ini).days + 1
    sd   = [(i + 1) for i in range(dias) if (data_ini + datetime.timedelta(days=i)).weekday() == 6]
    data_ini = datetime.datetime.strptime(data_ini_str, "%d/%m/%Y")
    data_fi  = datetime.datetime.strptime(data_fim_str, "%d/%m/%Y")
    dic_ui_data["dias"]         = dias
    dic_ui_data["SD"]               = sd
    dic_ui_data["data_inicio_val"]  = data_ini.date()
    dic_ui_data["data_fim_val"]     = data_fi.date()
    dic_ui_data["Num_turnos"]      = int(dic_ui_widgets["widgets"]["in_turnos"].get())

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

    btn_executar.configure(state = "disabled", text="Otimizando...")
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
# Debug ####
def teste_rafa(dic_ui_widgets, dic_ui_data):
    print("Teste Rafa")

def teste_leo(dic_ui_widgets, dic_ui_data):
    print("Teste Leo")
    