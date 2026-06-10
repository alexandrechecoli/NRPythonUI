import gurobipy as gp
from gurobipy import Model, GRB
import pandas as pd
from xlsxwriter.utility import xl_col_to_name
import numpy as np
import sys
import os
import json


def optimize_nurse_scheduling(caminho_entrada, caminho_saida):

    with open(caminho_entrada, 'r', encoding='utf-8') as f:
        dados = json.load(f)

    # -------------------------------------------------------------------------
    # PARÂMETROS GERAIS
    # -------------------------------------------------------------------------
    dg = dados["dados_gerais"]

    n_enfermeiras = int(dg["Num_enfermeiras"])
    dias          = int(dg["Num_dias"])
    turnos        = int(dg["Num_turnos"])
    M             = int(dg["Max_dias_sem_folga"])
    min_folga_domingo = int(dg["Min_folgas_domingo"])
    Lmax          = int(dg["Max_viol_turn_extras"])

    # Conjuntos 1-based
    N = range(1, n_enfermeiras + 1)
    D = range(1, dias + 1)
    S = range(1, turnos + 1)

    # Demanda R[s,d]  — chaves do JSON são nomes de turno (ex: "turno_1", "manha"…)
    # A ordem de inserção do dict determina s=1,2,3...
    R = []
    for demanda_lista in dg["Dem_enf_turno"].values():
        R.append(demanda_lista)
    Rsd = {(s, d): R[s-1][d-1] for s in S for d in D}

    # Domingos (lista de dias, 1-based)
    SD = dg["domingos"]
    indices_sd = list(range(1, len(SD) + 1))

    # -------------------------------------------------------------------------
    # DADOS POR ENFERMEIRA
    # -------------------------------------------------------------------------
    # O JSON usa nomes como chaves; mantemos a ordem de inserção como índice n
    nomes_enf = list(dados["enfermeiras"].keys())
    enfermeiras = nomes_enf  # lista de nomes (0-based internamente)

    # Férias: V[n,d] — converte lista de dias em indicador
    Vnd = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        ferias_dias = set(dados["enfermeiras"][nome]["ferias"])
        for d in D:
            Vnd[(n, d)] = 1 if d in ferias_dias else 0

    vac_indicator = Vnd  # alias semântico
    vac_count = {n: sum(Vnd[(n, d)] for d in D) for n in N}

    # Tipo: 0 → T1, 1 → T2
    T1, T2 = [], []
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        tipo = int(dados["enfermeiras"][nome]["tipo_func"])
        if tipo == 0:
            T1.append(n)
        else:
            T2.append(n)

    # LS1n — "Último Domingo" (penúltimo domingo antes do planejamento)
    # No Excel era LS1n; no JSON não existe campo separado.
    # O campo "ultimos_domingos_trabalhados" = [k1, k2] onde k1=penúltimo, k2=último.
    # LS1n corresponde ao valor ANTERIOR a esses dois, que o Excel chamava de
    # "Último Domingo" (linha separada). Como o JSON não tem esse campo,
    # usamos 0 como padrão conservador (mesma lógica do Excel quando vazio).
    LS1n_dict = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        LS1n_dict[n] = 0  # campo não presente no JSON — padrão seguro

    # LS2nk — últimos dois domingos trabalhados [k=1 penúltimo, k=2 último]
    LS2nk_dict = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        ls2 = dados["enfermeiras"][nome]["ultimos_domingos_trabalhados"]
        LS2nk_dict[(n, 1)] = int(ls2[0])
        LS2nk_dict[(n, 2)] = int(ls2[1])

    # LDn — fez turno extra no último dia do mês anterior
    LDn_dict = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        LDn_dict[n] = int(dados["enfermeiras"][nome]["fez_turno_extra_ultimo_dia"])

    # LWn — dias consecutivos trabalhados antes do planejamento
    LWn_dict = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        LWn_dict[n] = int(dados["enfermeiras"][nome]["dias_trab_antes_planejamento"])

    # And — dias preferidos de folga: converte lista de dias em indicador
    And_nd = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        folga_dias = set(dados["enfermeiras"][nome]["dias_pret_folga"])
        for d in D:
            And_nd[(n, d)] = 1 if d in folga_dias else 0

    # On — mínimo de dias de folga
    On_dict = {}
    for idx, nome in enumerate(nomes_enf):
        n = idx + 1
        On_dict[n] = int(dados["enfermeiras"][nome]["num_min_folga"])

    # -------------------------------------------------------------------------
    # MODELO GUROBI  (idêntico ao original — nenhuma linha alterada)
    # -------------------------------------------------------------------------
    modelo2 = gp.Model()

    X    = modelo2.addVars(S, N, D, vtype=GRB.BINARY,  name="X")
    Y    = modelo2.addVars(N, D,    vtype=GRB.BINARY,  name="Y")
    P    = modelo2.addVars(N, S,    vtype=GRB.BINARY,  name="P")
    G    = modelo2.addVars(N, indices_sd, vtype=GRB.BINARY,  name="G")
    Z    = modelo2.addVars(N, D,    vtype=GRB.BINARY,  name="Z")
    E    = modelo2.addVars(N, D,    vtype=GRB.BINARY,  name="E")
    L    = modelo2.addVars(S, D,    vtype=GRB.INTEGER, name="L")
    O    = modelo2.addVars(N,       vtype=GRB.INTEGER, name="O")
    Omax = modelo2.addVar(           vtype=GRB.INTEGER, name="Omax")
    Emax = modelo2.addVar(           vtype=GRB.INTEGER, name="Emax")

    w1, w2, w3 = 1, 100, 1
    modelo2.setObjective(
        w1*Emax + w2*gp.quicksum(L[s,d] for s in S for d in D) + w3*Omax,
        GRB.MINIMIZE
    )

    # 1. Demanda mínima
    for s in S:
        for d in D:
            modelo2.addConstr(
                gp.quicksum(X[s,n,d] for n in N) + L[s,d] >= Rsd[(s,d)],
                name=f"MinDemand_{s}_{d}"
            )
    # 2. Y ativo se X e vice-versa
    for n in N:
        for d in D:
            modelo2.addConstr(gp.quicksum(X[s,n,d] for s in S) <= dias*Y[n,d])
            modelo2.addConstr(Y[n,d] <= gp.quicksum(X[s,n,d] for s in S))
    # 3.1. Histórico (LWn_dict)
    for n in N:
        janela1 = M - LWn_dict[n] + 1
        if janela1 > 0:
            modelo2.addConstr(
                gp.quicksum(Y[n, d] for d in range(1, janela1 + 1)) <= M - LWn_dict[n]
            )
    # 3.2. Janelas móveis de M+1 dias
    for n in N:
        for h in range(1, dias - M + 1):
            modelo2.addConstr(
                gp.quicksum(Y[n, d] for d in range(h, h + M + 1)) <= M
            )
    # 4. Turno prioritário único
    for n in N:
        modelo2.addConstr(gp.quicksum(P[n,s] for s in S) == 1)
    # 5. Vincular P e X
    for n in N:
        for s in S:
            for d in D:
                modelo2.addConstr(Y[n,d] + P[n,s] <= X[s,n,d] + 1)
    # 6. Mínimo de dias de folga totais
    for n in N:
        modelo2.addConstr(
            gp.quicksum(Y[n,d] for d in D) <= dias - vac_count[n] - On_dict[n],
            name=f"MinFolgas_{n}"
        )
    # 7. Zerar Y em férias
    for n in N:
        for d in D:
            modelo2.addConstr(
                Y[n, d] <= 1 - vac_indicator[(n, d)],
                name=f"Ferias_{n}_{d}"
            )
    # 8. Turno-extra E
    for n in N:
        for d in D:
            modelo2.addConstr(gp.quicksum(X[s,n,d] for s in S) - 1 <= turnos*E[n,d])
            modelo2.addConstr(2*E[n,d] <= gp.quicksum(X[s,n,d] for s in S))
    # 9. Violação turno-extra Z
    for idx, d in enumerate(D):
        for n in N:
            if idx == 0:
                modelo2.addConstr(LDn_dict[n] + Y[n,d] <= Z[n,d] + 1)
                modelo2.addConstr(2*Z[n,d] <= LDn_dict[n] + Y[n,d])
            else:
                d_prev = d - 1
                modelo2.addConstr(E[n,d_prev] + Y[n,d] <= Z[n,d] + 1)
                modelo2.addConstr(2*Z[n,d] <= E[n,d_prev] + Y[n,d])
    # 10. Domingos tipo 1
    for n in T1:
        modelo2.addConstr(LS1n_dict[n] <= 1 - Y[n, SD[0]])
        for i in range(len(SD)-1):
            d0, d1 = SD[i], SD[i+1]
            modelo2.addConstr(Y[n,d0] <= 1 - Y[n,d1])
    # 11. Domingos tipo 2
    for n in T2:
        modelo2.addConstr(LS2nk_dict[(n,1)] + LS2nk_dict[(n,2)] <= 2 - Y[n, SD[0]])
        if len(SD) >= 2:
            modelo2.addConstr(LS2nk_dict[(n,2)] + Y[n,SD[0]] <= 2 - Y[n, SD[1]])
        for i in range(len(SD)-2):
            d0 = SD[i]; d1 = SD[i+1]; d2 = SD[i+2]
            modelo2.addConstr(Y[n,d0] + Y[n,d1] <= 2 - Y[n,d2])
    # 12. Pelo menos um fim de semana de folga
    for n in N:
        modelo2.addConstr(gp.quicksum(G[n, i] for i in indices_sd) >= 1)
        for idx, i in enumerate(indices_sd):
            d_sun = SD[idx]
            d_sab = d_sun - 1
            if d_sun == 1:
                modelo2.addConstr(LDn_dict[n] + Y[n, d_sun] <= 2 * (1 - G[n, i]))
            else:
                modelo2.addConstr(Y[n, d_sab] + Y[n, d_sun] <= 2 * (1 - G[n, i]))
    # 13. Emax e Omax
    for n in N:
        modelo2.addConstr(gp.quicksum(E[n,d] for d in D) <= Emax)
        modelo2.addConstr(O[n] == gp.quicksum(And_nd[(n,d)] * Y[n,d] for d in D))
        modelo2.addConstr(O[n] <= Omax)
    # 14. Máximo de violações de turno extra
    for n in N:
        modelo2.addConstr(gp.quicksum(Z[n,d] for d in D) <= Lmax)

    modelo2.optimize()

    # -------------------------------------------------------------------------
    # INFACTÍVEL
    # -------------------------------------------------------------------------
    if modelo2.status == GRB.INFEASIBLE:
        modelo2.computeIIS()
        iis_path = os.path.join(caminho_saida, "modelo2_iis_3.ilp")
        modelo2.write(iis_path)
        print(f"Modelo é infactível. IIS escrito em '{iis_path}'.")
        for c in modelo2.getConstrs():
            if c.IISConstr:
                print(f"IIS: {c.ConstrName}")
        for v in modelo2.getVars():
            if v.IISLB + v.IISUB > 0:
                print(f"IIS var: {v.VarName}")
        sys.exit(0)

    # -------------------------------------------------------------------------
    # SOLUÇÃO ÓTIMA
    # -------------------------------------------------------------------------
    if modelo2.status == GRB.OPTIMAL:
        dados_x = []
        for n in N:
            for d in D:
                for s in S:
                    valor = X[s, n, d].X
                    nome_enf = enfermeiras[n - 1]
                    dados_x.append([s, n, nome_enf, d, valor])

        df_x = pd.DataFrame(dados_x, columns=["Turno", "IdxEnfermeira", "NomeEnfermeira", "Dia", "Trabalha"])
        df_x["Trabalha"] = df_x["Trabalha"].apply(lambda x: round(x, 2)).replace(-0.0, 0)
        df_x = df_x.sort_values(by=["IdxEnfermeira", "Dia", "Turno"])

        caminho_arquivo_csv   = os.path.join(caminho_saida, "Resultado_Enfermeiras.csv")
        caminho_arquivo_excel = os.path.join(caminho_saida, "Resultado_Enfermeiras.xlsx")
        df_x.to_csv(caminho_arquivo_csv, index=False)
        df_x.to_excel(caminho_arquivo_excel, index=False)
        print(f"Salvo CSV e Excel 'raw' em:\n{caminho_arquivo_csv}\n{caminho_arquivo_excel}")

        df_trabalha = df_x[df_x["Trabalha"] == 1]
        pivot = df_trabalha.pivot_table(
            index="NomeEnfermeira",
            columns="Dia",
            values="Turno",
            aggfunc=lambda x: ', '.join(map(str, x))
        ).fillna("-")

        nurse_type = {}
        for idx, nurse_name in enumerate(enfermeiras, start=1):
            if idx in T1:
                nurse_type[nurse_name] = "Tipo 1"
            elif idx in T2:
                nurse_type[nurse_name] = "Tipo 2"
            else:
                nurse_type[nurse_name] = "Desconhecido"

        pivot = pivot.reset_index()
        pivot["Tipo"] = pivot["NomeEnfermeira"].map(nurse_type)

        for dia in range(1, dias + 1):
            if dia not in pivot.columns:
                pivot[dia] = "-"

        def to_int(x):
            if isinstance(x, int):
                return x
            elif isinstance(x, str) and x.isdigit():
                return int(x)
            return float('inf')

        day_cols = sorted([c for c in pivot.columns if c not in ["NomeEnfermeira", "Tipo"]], key=to_int)

        pivot["Idx"] = pivot["NomeEnfermeira"].apply(
            lambda nome: nomes_enf.index(nome) if nome in nomes_enf else 999
        )
        pivot = pivot.sort_values(by="Idx").drop(columns="Idx")
        pivot.rename(columns={"NomeEnfermeira": "Enfermeira"}, inplace=True)
        pivot = pivot[["Enfermeira", "Tipo"] + day_cols]

        caminho_pivot_excel = os.path.join(caminho_saida, "Resultado_Enfermeiras_Pivot.xlsx")
        os.makedirs(os.path.dirname(caminho_pivot_excel), exist_ok=True)

        writer = pd.ExcelWriter(caminho_pivot_excel, engine='xlsxwriter')
        pivot.to_excel(writer, sheet_name='Pivot', startrow=0, header=True, index=False)

        workbook  = writer.book
        worksheet = writer.sheets['Pivot']
        sunday_format = workbook.add_format({'bg_color': '#FFC7CE'})

        for i, col_name in enumerate(pivot.columns):
            if col_name not in ["Enfermeira", "Tipo"]:
                try:
                    dia = int(col_name)
                except ValueError:
                    continue
                if dia in SD:
                    worksheet.set_column(i, i, None, sunday_format)

        writer.close()
        print(f"Pivot salvo em: {caminho_pivot_excel}")
