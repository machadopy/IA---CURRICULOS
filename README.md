# IA-Currículos

Script Python que monitora uma caixa de e-mail via IMAP, usa a API do Gemini para analisar vagas e feedbacks de processos seletivos contra os critérios do candidato, e envia alertas via Telegram Bot.

## 📋 Sobre o projeto

O objetivo do projeto é automatizar a triagem de e-mails relacionados a vagas de emprego: em vez de ler manualmente cada e-mail recebido, o script conecta na caixa de entrada, identifica mensagens relevantes (vagas, feedbacks de recrutadores etc.), envia o conteúdo para a IA do Gemini analisar contra um conjunto de critérios do candidato (skills, área de atuação, nível da vaga) e retorna um alerta via Telegram, além de poder gerenciar flags/marcações no e-mail.

## 🚀 Como funciona

1. **Conexão IMAP**: o script acessa a caixa de e-mail configurada
2. **Filtragem**: identifica e-mails relevantes (vagas, respostas de processos seletivos)
3. **Análise via IA**: o conteúdo é enviado para a API do Gemini, que compara a vaga/feedback com os critérios do candidato
4. **Notificação**: o resultado da análise é enviado para o usuário via Telegram Bot
5. **Gestão de e-mail**: o script pode aplicar flags/marcar e-mails já processados

## 🛠️ Tecnologias

- **Python**
- **IMAP** (acesso à caixa de e-mail)
- **Google Gemini API** (análise de conteúdo)
- **Telegram Bot API** (notificações/alertas)
- **Pytest** (testes)

## 📁 Estrutura do projeto

```
IA---CURRICULOS/
├── main/          # Lógica principal do script (IMAP, integração com Gemini e Telegram)
├── tests/         # Testes automatizados
├── pytest.ini
└── .gitignore
```

## ⚙️ Como rodar localmente

### Pré-requisitos
- Python 3.x
- Conta de e-mail com acesso IMAP habilitado
- Chave de API do Google Gemini
- Bot do Telegram criado (token de acesso)

### Instalação

```bash
# Clone o repositório
git clone https://github.com/machadopy/IA---CURRICULOS.git
cd IA---CURRICULOS

# Crie e ative o ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Instale as dependências
pip install -r requirements.txt

# Configure as variáveis de ambiente (e-mail, senha de app, chave Gemini, token do Telegram)
# crie um arquivo .env com as credenciais necessárias

# Execute o script
python main/main.py
```

## ✅ Testes

```bash
pytest
```

## ⚠️ Limitações conhecidas

- O plano gratuito (Free Tier) da API do Gemini possui cota limitada de requisições, o que pode causar interrupções no processamento em uso mais intenso.

## 📬 Contato

Marcio Vitor Machado
