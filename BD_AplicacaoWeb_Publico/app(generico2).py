from flask import Flask, render_template, request
import mysql.connector
import pandas as pd

app = Flask(__name__)

#função para conectar o banco mysql
def obter_conexao():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="jogos_steam"
        )

@app.route('/')
def index():
    conn = obter_conexao()
    
    #pegando o termo de pesquisa caso o usuario tenha digitado algo na barra de busca
    termo_busca = request.args.get('busca', '')
    estudio_escolhido = request.args.get('estudio', '')
    idioma_escolhido = request.args.get('idioma', '')
    jogo_conquista_escolhido = request.args.get('jogo_conquista', '')
    
    #modalidade idioma (dub, leg, IU)
    tem_dublagem = request.args.get('dublagem')
    tem_legenda = request.args.get('legenda')
    tem_interface = request.args.get('interface')
    
    #filtro preco
    condicao_preco = request.args.get('condicao_preco', '')
    valor_preco = request.args.get('valor_preco', '')
    
    #verifica filtro ativo
    tem_filtro_ativo = bool(estudio_escolhido or idioma_escolhido or (condicao_preco and valor_preco))
    tem_filtro_conquista = bool(jogo_conquista_escolhido)

    #busca para menu suspenso
    df_estudios = pd.read_sql("select id_estudio, nome_estudio from estudio order by nome_estudio ASC;", conn)
    df_idiomas = pd.read_sql("select id_idioma, nome_idioma from idioma order by nome_idioma ASC;", conn)
    df_todos_jogos = pd.read_sql("select steam_appid, titulo from jogos order by titulo ASC", conn)
    
    #executando a consulta 1: listagem de jogos e desenvolvedores
    query_1 = """
        select
            j.steam_appid,
            j.titulo as Nome_Jogo,
            j.preco,
            e.nome_estudio as Estudio,
            p.nome_publisher as Publisher
        from jogos j
        inner join estudio e on j.fk_Estudio_id_estudio = e.id_estudio
        inner join publisher p on j.fk_Publisher_id_publisher = p.id_publisher;
    """
    df1_jogos = pd.read_sql(query_1, conn)
    
    #executando consulta 2: exibicao de todos os estudios e seus jogos
    query_2 = """
        select
            e.nome_estudio as Estudio,
            j.titulo as Nome_jogo,
            j.preco
        from estudio e
        left join jogos j on e.id_estudio = fk_Estudio_id_estudio;
    """
    df2_jogos = pd.read_sql(query_2, conn)
    
    #executando consulta 3: precos extremos
    query_3 = """
        select titulo, preco, 'Mais Caro' as Categoria
        from jogos
        where preco = (select max(preco)from jogos)
        union
        select titulo, preco, 'Mais Barato (Pago)' as Categoria
        from jogos
        where preco = (select min(preco) from jogos where preco > 0);
    """
    df3_jogos = pd.read_sql(query_3, conn)
    
    #executando consulta 4: jogos acima da media de preco
    query_4 = """
        select titulo, preco, moeda
        from jogos
        where preco > (select avg(preco) from jogos where preco > 0)
        order by preco desc;
    """
    df4_jogos = pd.read_sql(query_4, conn)
    
    #executando consulta 5: quantidade de conquistas mais raras
    query_5 = """
        select j.steam_appid, j.titulo, resumo.Quantidade_conquistas,
            c.nome_conquista as Nome_menor_porcentagem, greatest(round(resumo.Menor_porcentagem, 1), 0.1) as Menor_porcentagem
        from jogos j
        inner join conquistas c on j.steam_appid = c.fk_Jogos_steam_appid
        inner join (
            select fk_Jogos_steam_appid,
                count(*) as Quantidade_conquistas,
                min(porcentagem_de_jogadores_conquistaram) as Menor_porcentagem
            from conquistas
            group by fk_Jogos_steam_appid
        ) as resumo on j.steam_appid = resumo.fk_Jogos_steam_appid
        where c.porcentagem_de_jogadores_conquistaram = Menor_porcentagem;
    """
    df5_jogos = pd.read_sql(query_5, conn)
    
    #executando consulta 6: busca por dublagem e legenda
    query_6 = """
        select j.titulo,
            j.preco,
            i.nome_idioma,
            if(de.suporta_dublagem = 1, 'Sim', 'Não') as suporta_dublagem,
            if(de.suporta_legenda = 1, 'Sim', 'Não') as suporta_legenda
        from jogos j
        inner join disponivel_em de on j.steam_appid = de.fk_Jogos_steam_appid
        inner join idioma i on de.fk_Idioma_id_idioma = i.id_idioma
        where i.nome_idioma = 'Português (Brasil)'
        and de.suporta_dublagem = 1
        and de.suporta_legenda = 1
        order by j.titulo ASC;
    """
    df6_jogos = pd.read_sql(query_6, conn)
    
    #consulta dinamica
    if termo_busca:
        query_busca = f"""
            select steam_appid, titulo, preco, moeda, descricao
            from jogos
            where titulo LIKE '%{termo_busca}%'
            order by titulo ASC;
        """
    else:
        query_busca = "select steam_appid, titulo, preco, moeda, descricao from jogos limit 10;"
        
    df_busca = pd.read_sql(query_busca, conn)
    
    #logica dos filtros interativos avançados
    if tem_filtro_ativo:
        # Se o usuário filtrou por IDIOMA, exibimos as colunas de idioma e suporte
        if idioma_escolhido:
            query_interativa = f"""
                select 
                    j.steam_appid, 
                    j.titulo, 
                    j.preco, 
                    j.moeda, 
                    e.nome_estudio, 
                    i.nome_idioma,
                    if(de.suporta_dublagem=1, 'Sim', 'Não') as dublagem,
                    if(de.suporta_legenda=1, 'Sim', 'Não') as legenda,
                    if(de.suporta_interface=1, 'Sim', 'Não') as interface,
                    j.descricao as descricao
                from jogos j
                inner join estudio e on j.fk_Estudio_id_estudio = e.id_estudio
                inner join disponivel_em de on j.steam_appid = de.fk_Jogos_steam_appid
                inner join idioma i on de.fk_Idioma_id_idioma = i.id_idioma
                where i.id_idioma = '{idioma_escolhido}'
            """
            if tem_dublagem:
                query_interativa += " and de.suporta_dublagem = 1"
            if tem_legenda:
                query_interativa += " and de.suporta_legenda = 1"
            if tem_interface:
                query_interativa += " and de.suporta_interface = 1"
                
            query_interativa += " order by j.titulo ASC limit 50;"
            
        else:
            # Se filtrou por ESTÚDIO ou PREÇO, listamos os jogos de forma limpa e sem duplicações
            query_interativa = """
                select 
                    j.steam_appid, 
                    j.titulo, 
                    j.preco, 
                    j.moeda, 
                    e.nome_estudio,
                    j.descricao as descricao
                from jogos j
                inner join estudio e on j.fk_Estudio_id_estudio = e.id_estudio
                left join disponivel_em de on j.steam_appid = de.fk_Jogos_steam_appid
                left join idioma i on de.fk_Idioma_id_idioma = i.id_idioma
                where 1=1
            """
            if estudio_escolhido:
                query_interativa += f" and e.id_estudio = '{estudio_escolhido}'"
                
            #filtro preco dinamico
            if condicao_preco and valor_preco:
                try:
                    val_float = float(valor_preco)
                    if condicao_preco == 'maior':
                        query_interativa += f" and j.preco > {val_float}"
                    elif condicao_preco == 'menor':
                        query_interativa += f" and j.preco < {val_float}"
                    elif condicao_preco == 'igual':
                        query_interativa += f" and j.preco = {val_float}"
                except ValueError:
                    pass
            
            query_interativa += " group by j.steam_appid, j.titulo, j.preco, j.moeda, e.nome_estudio order by j.preco ASC limit 50;"
        
        df_interativo = pd.read_sql(query_interativa, conn)
        
        df_interativo['titulo'] = df_interativo.apply(
            lambda row: f'<a href="#" data-bs-toggle="modal" data-bs-target="#modalDetalhe{row["steam_appid"]}" class="text-info fw-bold text-decoration-none"> {row["titulo"]} (Ver Detalhes)</a>',
            axis=1
        )
        
        tabela_interativa = df_interativo.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False, escape=False)
    else:
        tabela_interativa = None
        df_interativo = pd.DataFrame()
        
    #logica das Conquistas
    if tem_filtro_conquista:
        query_conquistas_jogo = f"""
            select
                c.nome_conquista as Conquista,
                concat(c.porcentagem_de_jogadores_conquistaram, '%') as Porcentagem_Jogadores
            from conquistas c
            where c.fk_Jogos_steam_appid = '{jogo_conquista_escolhido}'
            order by c.porcentagem_de_jogadores_conquistaram DESC;
        """
        df_conquistas_jogo = pd.read_sql(query_conquistas_jogo, conn)
        tabela_conquistas_jogo = df_conquistas_jogo.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
    else:
        tabela_conquistas_jogo = None
    
    conn.close()
    
   #Lista organizada contendo o título, a descrição técnica e a tabela convertida em HTML formatado
    consultas = [
        (
            "Catálogo Geral de Jogos e Desenvolvedoras",
            "Listagem completa cruzando as informações centrais de jogos, estúdios e publishers.",
            df1_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        ),
        (
            "Portfólio de Estúdios e Jogos Associados",
            "Relação de todos os desenvolvedores e seus respectivos títulos cadastrados na base.",
            df2_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        ),
        (
            "Análise de Preços Extremos (Mais Caro e Mais Barato)",
            "Destaque para o jogo de maior valor e do menor preço pago do catálogo.",
            df3_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        ),
        (
            "Jogos Acima da Média de Preço do Mercado",
            "Filtro avançado comparando o preço dos títulos com a média geral de preços da base.",
            df4_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        ),
        (
            "Métricas de Conquistas Raras",
            "Identificação das conquistas mais desafiadoras e com menor taxa de desbloqueio pelos jogadores.",
            df5_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        ),
        (
            "Jogos com Suporte Completo em Português (BR)",
            "Filtro especializado listando títulos com dublage e legendas nativas em PT-BR.",
            df6_jogos.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
        )
    ]
    
    tabela_busca = df_busca.to_html(classes='table table-dark-custom table-hover table-striped m-0', index=False)
    
    #envia a lista compacta de consultas para o HTML renderizar com o loop for
    return render_template(
        'index.html', 
        consultas=consultas, 
        tabela_busca=tabela_busca, 
        termo_busca=termo_busca,
        df_busca=df_busca,
        df_estudios=df_estudios,
        df_idiomas=df_idiomas,
        df_todos_jogos=df_todos_jogos,
        df_interativo=df_interativo,
        tabela_interativa=tabela_interativa,
        tabela_conquistas_jogo=tabela_conquistas_jogo,
        estudio_escolhido=estudio_escolhido,
        idioma_escolhido=idioma_escolhido,
        tem_dublagem=tem_dublagem,
        tem_legenda=tem_legenda,
        tem_interface=tem_interface,
        tem_filtro_ativo=tem_filtro_ativo,
        tem_filtro_conquista=tem_filtro_conquista,
        condicao_preco=condicao_preco,
        valor_preco=valor_preco)
        
if __name__ == '__main__':
    app.run(debug=True)