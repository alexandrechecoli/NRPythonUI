from app_context import create_context
from ui_builder import init_ui

if __name__ == "__main__":
    dic_ui_widgets    = create_context() # Cria todos os dados da interface nesse dic
    dic_ui_data       = {} # Dic para armazenar os dados de entrada do usuário, que serão usados para gerar a escala. Ex: {"enfermeiras": [{"nome": "Maria", "dias_trabalho": [0,2,4], "turnos_trabalho": [1,2]}, ...], "dias": 7, "turnos": 3}
    dic_ui_data["dados_demanda"] = []
    dic_ui_data["dados_enfermeiras"] = []

    #dic_config = 
    app            = init_ui(dic_ui_widgets, dic_ui_data) # Constrói a interface usando os dados do dic_ui_data e retorna a janela principal (app)
    app.mainloop()
   