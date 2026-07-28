"""
Validador de Vagas - Compara o texto de vagas recebidas por email
com o perfil do candidato, categorizado por área de conhecimento.

Autor base: Marcio Vitor Machado
"""

import re
from dataclasses import dataclass, field


# =========================================================
# PERFIL DO CANDIDATO - CATEGORIZADO POR ÁREA
# =========================================================

PERFIL = {
    "dados_pessoais": {
        "nome": "Marcio Vitor Machado",
        "localizacao": "São José dos Pinhais, PR",
        "telefone": "(41) 9 9529-1019",
        "email": "machaddopy@gmail.com",
        "linkedin": "linkedin.com/in/marciovitormachado/",
        "github": "github.com/machadopy",
        "portfolio": "resume.machadopy.me",
    },

    "resumo_profissional": (
        "Desenvolvedor Full Stack Python focado em Django e Django REST Framework. "
        "Experiência prática na implantação de aplicações em produção (VPS DigitalOcean) "
        "utilizando Nginx e Gunicorn. Sólido conhecimento em Engenharia de Prompt, "
        "metodologias ágeis (Scrum via GitHub Projects) e TDD com PostgreSQL. "
        "Busca oportunidade como Júnior."
    ),

    # Adicionadas abreviações comuns de mercado
    "nivel_almejado": ["júnior", "junior", "jr", "jr.", "trainee", "estágio", "estagio"],

    # --- Áreas / categorias de skills ---
    "linguagens": ["Python", "JavaScript", "SQL", "C"],

    "frameworks_web": [
        "Django", "Django REST Framework", "DRF", "Bootstrap", "HTML5", "CSS3"
    ],

    "devops_infra": [
        "Docker", "Git", "GitHub", "Agile", "Scrum", "VPS", "DigitalOcean",
        "Nginx", "Gunicorn"
    ],

    "banco_dados": ["PostgreSQL", "SQLite"],

    "outros": [
        "TDD", "Pytest", "Engenharia de Prompt", "Prompt Engineering",
        "Figma", "UX", "UI", "Supabase"
    ],

    "projetos": [
        {
            "nome": "FuelProject – Sistema de Gestão de Frotas e Reembolsos",
            "descricao": (
                "Web App Full Stack com Django e PostgreSQL para controle financeiro "
                "e logístico. Aplicação de TDD, deploy em VPS DigitalOcean com Nginx, "
                "Gunicorn e SSL. Gestão via GitHub Projects (fluxo Scrum)."
            ),
        },
        {
            "nome": "BrDev – Plataforma de Comunidade",
            "descricao": (
                "Protótipo com UX Research e mapeamento de jornada do desenvolvedor. "
                "Interfaces de alta fidelidade no Figma."
            ),
        },
    ],

    "formacao": [
        "Análise e Desenvolvimento de Sistemas – Cruzeiro do Sul (previsão conclusão 08/2027, 3º período)",
        "Bacharelado em Administração – UFPR (cursando, iniciado em 2023)",
        "Técnico em Eletroeletrônica – Instituto Tibagi (concluído em 2019)",
    ],

    "cursos_certificacoes": [
        "Docker e Git/GitHub - Versionamento e Containerização (Udemy)",
        "APIs REST com Django REST Framework - Geek University (Udemy)",
        "Engenharia de Prompt para Desenvolvedores (2026)",
        "UX Design e Prototipagem (2026)",
        "Inglês (B2) - Certificado EF SET 56 PTS",
        "Python e JavaScript - Curso em Vídeo (Gustavo Guanabara)",
    ],

    "experiencia_profissional": [
        {
            "empresa": "Serede / Oi S.A.",
            "cargo": "Técnico de Telecomunicações",
            "periodo": "2023 – 2024",
            "descricao": (
                "Resolução de problemas técnicos em infraestrutura de fibra ótica (FTTH) "
                "e suporte técnico especializado."
            ),
        }
    ],

    "requisitos": {
        "pretensao_salarial_minima": 3000,
        "cidades_aceitas": [
            "curitiba", "pinhais", "sao jose dos pinhais", "sjp", "remoto", "home office"
        ],
    }
}


# =========================================================
# LÓGICA DE VALIDAÇÃO DE VAGAS
# =========================================================

@dataclass
class ResultadoValidacao:
    pontuacao: int = 0
    categorias_encontradas: dict = field(default_factory=dict)
    termos_encontrados: list = field(default_factory=list)
    nivel_compativel: bool = False
    percentual_match: float = 0.0


def _normalizar(texto: str) -> str:
    """Remove acentos simples e coloca em minúsculo para comparação."""
    texto = texto.lower()
    substituicoes = {
        "á": "a", "à": "a", "ã": "a", "â": "a",
        "é": "e", "ê": "e",
        "í": "i",
        "ó": "o", "õ": "o", "ô": "o",
        "ú": "u",
        "ç": "c",
    }
    for orig, novo in substituicoes.items():
        texto = texto.replace(orig, novo)
    return texto


def _categorias_de_skills(perfil: dict) -> dict:
    """Retorna apenas as categorias que contêm listas de termos/skills."""
    chaves_skills = [
        "linguagens", "frameworks_web", "devops_infra", "banco_dados", "outros"
    ]
    return {chave: perfil[chave] for chave in chaves_skills if chave in perfil}


def validar_vaga(texto_email: str, perfil: dict = PERFIL) -> ResultadoValidacao:
    """
    Analisa o texto de uma vaga recebida por email e verifica a
    compatibilidade com o perfil do candidato, categoria por categoria.
    """
    texto_norm = _normalizar(texto_email)
    resultado = ResultadoValidacao()

    total_termos = 0
    for categoria, termos in _categorias_de_skills(perfil).items():
        encontrados = []
        for termo in termos:
            termo_norm = _normalizar(termo)
            
            # Se o termo for muito curto (ex: "C" ou "UI"), usamos limites de palavra (\b)
            # para evitar dar match com subpalavras (ex: "C" dentro de "clinica").
            if len(termo_norm) <= 2:
                padrao = rf"\b{re.escape(termo_norm)}\b"
            else:
                padrao = re.escape(termo_norm)

            if re.search(padrao, texto_norm):
                encontrados.append(termo)

        total_termos += len(termos)
        if encontrados:
            resultado.categorias_encontradas[categoria] = encontrados
            resultado.termos_encontrados.extend(encontrados)

    resultado.pontuacao = len(resultado.termos_encontrados)
    resultado.percentual_match = round(
        (resultado.pontuacao / total_termos) * 100, 1
    ) if total_termos else 0.0

    # Checa nível (júnior, junior, jr, trainee, estágio etc.) com limite de palavra
    resultado.nivel_compativel = any(
        re.search(rf"\b{re.escape(_normalizar(nivel))}\b", texto_norm)
        for nivel in perfil["nivel_almejado"]
    )

    return resultado


def gerar_relatorio(texto_email: str, perfil: dict = PERFIL) -> str:
    """Gera um relatório legível sobre a compatibilidade da vaga."""
    r = validar_vaga(texto_email, perfil)

    linhas = []
    linhas.append("=" * 40)
    linhas.append("RELATÓRIO DE MATCH TÉCNICO")
    linhas.append("=" * 40)
    linhas.append(f"Match de Skills: {r.percentual_match}% ({r.pontuacao} termos)")
    linhas.append(f"Nível Júnior/Estágio: {'Sim' if r.nivel_compativel else 'Não identificado'}")
    linhas.append("")

    if r.categorias_encontradas:
        linhas.append("Skills Identificadas:")
        for categoria, termos in r.categorias_encontradas.items():
            linhas.append(f" - {categoria}: {', '.join(termos)}")
    else:
        linhas.append("Nenhuma correspondência de skills direta.")

    linhas.append("=" * 40)
    return "\n".join(linhas)