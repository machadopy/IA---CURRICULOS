import os
import json
import time
import imaplib
import email
from email.header import decode_header
import requests
from dotenv import load_dotenv

from curriculo import PERFIL, validar_vaga, gerar_relatorio

load_dotenv()

ARQUIVO_PROCESSADOS = os.path.join(os.path.dirname(__file__), "processados.json")


def deve_reavaliar(analise_ia):
    """Retorna True quando a IA não considerou o e-mail interessante."""
    return "INTERESSANTE: SIM" not in analise_ia.upper()


def enviar_telegram(mensagem):
    """Envia a notificação formatada para o canal/chat do Telegram."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": mensagem,
        "parse_mode": "Markdown"
    }

    try:
        response = requests.post(url, data=payload)
        response.raise_for_status()
    except Exception as e:
        print(f"Erro ao enviar mensagem no Telegram: {e}")
        raise e


def _montar_prompt(assunto, corpo_email):
    corpo_resumido = corpo_email[:2000]
    return f"""
Você é um analisador de vagas de TI. Analise o e-mail e decida se a vaga/feedback é interessante.

REGRAS:
1. Feedback de processo seletivo (entrevista, avanço de fase): SIM.
2. Salário declarado explicitamente abaixo de R$ 3.000,00: NÃO.
3. Vaga presencial/híbrida fora de Curitiba ou São José dos Pinhais: NÃO.
4. Vaga compatível com perfil Júnior/Trainee/Estágio em Backend (Python/Django/REST), Suporte N2/N3 ou Infra: SIM.

E-MAIL:
Assunto: {assunto}
Corpo: {corpo_resumido}

Responda EXATAMENTE neste formato (3 linhas):
INTERESSANTE: [SIM ou NÃO]
MOTIVO: [Explicação curta de 1 linha]
RESUMO: [Pontos chave e link se houver]
"""


def analisar_vaga(assunto, corpo_email, tentativas=3):
    """Analisa o e-mail via Groq (endpoint compatível com OpenAI).
    Requer GROQ_API_KEY no .env. Free tier: 1.000 req/dia, 30 req/min —
    bem acima do volume deste projeto, mas ainda assim com retry/backoff
    para o caso raro de esbarrar no limite por minuto (429)."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise Exception("GROQ_API_KEY não configurada no .env.")

    prompt = _montar_prompt(assunto, corpo_email)
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }

    for tentativa in range(tentativas):
        response = requests.post(url, headers=headers, json=payload, timeout=30)

        if response.status_code == 429:
            if tentativa < tentativas - 1:
                tempo_espera = (tentativa + 1) * 15
                print(f"Rate limit da Groq atingido. Aguardando {tempo_espera}s ({tentativa + 1}/{tentativas})...")
                time.sleep(tempo_espera)
                continue
            response.raise_for_status()

        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


def decodificar_header(header_valor):
    """Auxiliar para decodificar assuntos de e-mail codificados."""
    if not header_valor:
        return ""
    partes = decode_header(header_valor)
    texto_decodificado = []
    for conteudo, encoding in partes:
        if isinstance(conteudo, bytes):
            texto_decodificado.append(conteudo.decode(encoding or "utf-8", errors="ignore"))
        else:
            texto_decodificado.append(str(conteudo))
    return "".join(texto_decodificado)


def extrair_corpo_email(msg):
    """Extrai o texto plano do e-mail."""
    corpo = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))

            if content_type == "text/plain" and "attachment" not in content_disposition:
                payload = part.get_payload(decode=True)
                if payload:
                    corpo = payload.decode(errors="ignore")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            corpo = payload.decode(errors="ignore")
    return corpo


def carregar_processados():
    """Carrega o conjunto de Message-IDs já analisados, para não reprocessar
    o mesmo e-mail em execuções repetidas (ex: reinício após erro)."""
    if not os.path.exists(ARQUIVO_PROCESSADOS):
        return set()
    try:
        with open(ARQUIVO_PROCESSADOS, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()


def salvar_processados(ids_processados):
    with open(ARQUIVO_PROCESSADOS, "w", encoding="utf-8") as f:
        json.dump(list(ids_processados), f)


def deve_chamar_ia(match_local, e_feedback_ou_vaga):
    """Filtro mais rígido: exige um match local mais forte antes de gastar
    cota de IA. Palavra-chave solta (ex: 'vaga' no corpo) já não basta sozinha."""
    match_forte = match_local.pontuacao >= 2 or match_local.nivel_compativel
    return match_forte or (e_feedback_ou_vaga and match_local.pontuacao >= 1)


def checar_emails():
    """Conecta via IMAP e processa os e-mails não lidos de forma segura."""
    processados = carregar_processados()

    try:
        mail = imaplib.IMAP4_SSL(os.getenv("IMAP_SERVER"))
        mail.login(os.getenv("EMAIL_USER"), os.getenv("EMAIL_PASS"))
        mail.select("inbox")

        status, messages = mail.search(None, 'UNSEEN')
        if status != 'OK' or not messages[0]:
            print("Nenhum e-mail novo não lido.")
            return

        email_ids = messages[0].split()

        for e_id in email_ids:
            subject = ""
            try:
                _, msg_data = mail.fetch(e_id, '(RFC822)')
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        message_id = msg.get("Message-ID", "")

                        if message_id and message_id in processados:
                            print(f"E-mail já processado anteriormente, pulando: {message_id}")
                            continue

                        subject = decodificar_header(msg["Subject"])
                        body = extrair_corpo_email(msg)

                        if not body.strip():
                            continue

                        # 1. Pré-Validação Local via Python
                        match_local = validar_vaga(f"{subject}\n{body}")

                        # 2. Palavras-chave gerais
                        palavras_chave_feedback = ["entrevista", "processo seletivo", "gupy", "catho", "linkedin", "feedback", "vaga"]
                        e_feedback_ou_vaga = any(p in subject.lower() or p in body.lower() for p in palavras_chave_feedback)

                        if deve_chamar_ia(match_local, e_feedback_ou_vaga):
                            analise_ia = analisar_vaga(subject, body)

                            if "INTERESSANTE: SIM" in analise_ia.upper():
                                relatorio_match = gerar_relatorio(f"{subject}\n{body}")

                                mensagem_alerta = (
                                    f"🚨 *Nova Oportunidade / Feedback Relevante!*\n\n"
                                    f"*Assunto:* `{subject}`\n\n"
                                    f"{analise_ia}\n\n"
                                    f"```\n{relatorio_match}\n```"
                                )
                                enviar_telegram(mensagem_alerta)
                                print(f"Notificação enviada com sucesso: {subject}")
                            else:
                                try:
                                    mail.create("Reavaliar")
                                except Exception:
                                    pass

                                mail.copy(e_id, "Reavaliar")
                                mail.store(e_id, '+FLAGS', '\\Seen')
                                print(f"E-mail movido para Reavaliar: {subject}")

                        if message_id:
                            processados.add(message_id)

            except Exception as e_processamento:
                # Se falhar na API ou Telegram, restaura como NÃO LIDO
                mail.store(e_id, '-FLAGS', '\\Seen')
                print(f"Erro no e-mail '{subject if subject else e_id}'. Mantido como NÃO LIDO. Detalhes: {e_processamento}")

        mail.close()
        mail.logout()

    except Exception as e:
        print(f"Erro durante a conexão IMAP: {e}")
    finally:
        salvar_processados(processados)


if __name__ == "__main__":
    checar_emails()
