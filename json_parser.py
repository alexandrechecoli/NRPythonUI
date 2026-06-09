# Faz as funções de JSON


# TODO RAFA
def criar_json(dic_ui_data):

    # Cria o json de input com os dados que já estão disponíveis no dic_ui_data.
    # Essa função ainda não precisa ter TODOS os dados que vão para otimizador,
    # pois ela é usada também para criar um json parcial, que é mostrado para o usuário na aba de input 
    # (para ele ter uma ideia de como deve ser o formato do json final).
    # No entanto, é necessário fazer uma conferência de quais dados já estão disponíveis no dic_ui_data, para não dar erro na hora de criar o json.

    # RAFA -> fazer essas verificações...
    # Por exemplo, ali logo abaixo, o valor "Num_enfermeiras" é coletado. Mas esse valor já está no dicionário?,
    # fazer todas as verificações, e se algum valor não estiver disponível, alocar um valor padrão (ex: 0 ou lista vazia) para evitar erros na criação do json.

    try:
        if "dias" not in dic_ui_data: return None
        demanda_por_turno = {f"turno_{i+1}": td for i, td in enumerate(dic_ui_data["dados_demanda"])}
        
        dados_gerais = {}
        dados_gerais["Max_dias_sem_folga"] = demanda_por_turno
        if "n_enfermeiras" in dic_ui_data:
            if "n_enfermeiras" in dic_ui_data and "dias" in dic_ui_data and "turnos" in dic_ui_data and "M" in dic_ui_data and "min_folga_domingo" in dic_ui_data and "Lmax" in dic_ui_data and "SD" in dic_ui_data:
                dados_gerais = {
                    "Num_enfermeiras": int(dic_ui_data["n_enfermeiras"]),
                    "Num_dias": dic_ui_data["dias"],
                    "Num_turnos": dic_ui_data["turnos"],
                    "Max_dias_sem_folga": dic_ui_data["M"],
                    "Min_folgas_domingo": dic_ui_data["min_folga_domingo"],
                    "Max_viol_turn_extras": dic_ui_data["Lmax"],
                    #"Dem_enf_turno": demanda_por_turno,
                    "domingos": dic_ui_data["SD"]
                }
        
        enf_obj = {}
        for enf in dic_ui_data["dados_enfermeiras"]:
            f_idx = [i+1 for i,v in enumerate(enf["ferias"]) if v==1]
            p_idx = [i+1 for i,v in enumerate(enf["dias_folga"]) if v==1]
            enf_obj[enf["nome"]] = {
                "ferias": f_idx, "dias_pret_folga": p_idx,
                "num_min_folga": int(enf["min_folgas"]), 
                "tipo_func": int(enf["tipo"]),
                "dias_trab_antes_planejamento": int(enf["dias_antes"]),
                "ultimos_domingos_trabalhados": enf["LS2"],
                "fez_turno_extra_ultimo_dia": enf["LD"]
            }
        return {"dados_gerais": dados_gerais, "enfermeiras": enf_obj}
    except Exception as e: 
        print(f"Erro silencioso JSON: {e}")
        return None

# TODO RAFA
def valida_input_json(json_input):
    # Valida todos os compos do json de input para entrar no otimizador.
    pass
