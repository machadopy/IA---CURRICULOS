import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from main.app import *
from main.curriculo import _normalizar, validar_vaga as validar_vaga_curriculo

# Garante que a raiz do projeto (IA - CURRICULOS) esteja no sys.path
# Garante que a raiz do projeto esteja no sys.path para o pytest

class TestCurriculo(unittest.TestCase):
    """Testes unitários para as funções puras de validação e regex do currículo."""

    def test_normalizar_remove_acentos_e_caixa_alta(self):
        texto = "Atenção: Vaga Júnior em São José dos Pinhais!"
        esperado = "atencao: vaga junior em sao jose dos pinhais!"
        self.assertEqual(_normalizar(texto), esperado)

    def test_validar_vaga_com_match_de_skills_e_nivel(self):
        email_fake = """
        Vaga: Desenvolvedor Python Júnior
        Requisitos: Django, PostgreSQL, Docker e Git.
        """
        resultado = validar_vaga(email_fake)
        self.assertTrue(resultado.nivel_compativel)
        self.assertGreaterEqual(resultado.pontuacao, 4)
        self.assertIn("Python", resultado.termos_encontrados)
        self.assertIn("Django", resultado.termos_encontrados)

    def test_validar_vaga_sem_match(self):
        email_fake = "Procura-se recepcionista para clínica médica."
        resultado = validar_vaga(email_fake)
        self.assertFalse(resultado.nivel_compativel)
        self.assertEqual(resultado.pontuacao, 0)
        self.assertEqual(resultado.percentual_match, 0.0)

    def test_gerar_relatorio_formato_esperado(self):
        email_fake = "Vaga Python Jr com Docker."
        relatorio = gerar_relatorio(email_fake)
        self.assertIn("RELATÓRIO DE MATCH TÉCNICO", relatorio)
        self.assertIn("Match de Skills:", relatorio)
        self.assertIn("Nível Júnior/Estágio: Sim", relatorio)


class TestAppLogic(unittest.TestCase):
    """Testes para regras de decisão e auxiliares do app.py."""

    def test_deve_reavaliar_quando_a_ia_nao_marcar_como_interessante(self):
        analise = "INTERESSANTE: NAO\nMOTIVO: perfil não bate\nRESUMO: vaga fora do escopo"
        self.assertTrue(deve_reavaliar(analise))

    def test_nao_deve_reavaliar_quando_a_ia_marcar_como_interessante(self):
        analise = "INTERESSANTE: SIM\nMOTIVO: vaga alinhada\nRESUMO: oportunidade compatível"
        self.assertFalse(deve_reavaliar(analise))

    def test_decodificar_header_string_simples_e_vazia(self):
        self.assertEqual(decodificar_header("Vaga Python"), "Vaga Python")
        self.assertEqual(decodificar_header(None), "")

    def test_extrair_corpo_email_simples(self):
        msg_mock = MagicMock()
        msg_mock.is_multipart.return_value = False
        msg_mock.get_payload.return_value = b"Corpo de teste do email"

        corpo = extrair_corpo_email(msg_mock)
        self.assertEqual(corpo, "Corpo de teste do email")

    def test_deve_chamar_ia_bloqueia_apenas_com_palavra_chave_solta(self):
        # Sem nenhum termo técnico e sem nível compatível: mesmo com
        # "vaga"/"linkedin" no corpo, não deve gastar cota de IA.
        match_local = validar_vaga_curriculo("Procura-se recepcionista, vaga via linkedin.")
        self.assertFalse(deve_chamar_ia(match_local, e_feedback_ou_vaga=True))

    def test_deve_chamar_ia_libera_com_nivel_compativel(self):
        match_local = validar_vaga_curriculo("Vaga Júnior de Python")
        self.assertTrue(deve_chamar_ia(match_local, e_feedback_ou_vaga=False))

    def test_deve_chamar_ia_libera_com_duas_skills_mesmo_sem_nivel(self):
        match_local = validar_vaga_curriculo("Vaga usando Django e PostgreSQL")
        self.assertTrue(deve_chamar_ia(match_local, e_feedback_ou_vaga=False))

    def test_carregar_e_salvar_processados(self, tmp_path=None):
        import tempfile
        import os as os_module
        with tempfile.TemporaryDirectory() as tmp:
            caminho = os_module.path.join(tmp, "processados.json")
            with patch("main.app.ARQUIVO_PROCESSADOS", caminho):
                self.assertEqual(carregar_processados(), set())
                salvar_processados({"<id1@teste>", "<id2@teste>"})
                self.assertEqual(carregar_processados(), {"<id1@teste>", "<id2@teste>"})


class TestIntegracoesMockadas(unittest.TestCase):
    """Testes para chamadas externas (Groq, Telegram e IMAP) isolados com Mocks."""

    @patch("main.app.requests.post")
    def test_analisar_vaga_chamada_correta(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "INTERESSANTE: SIM\nMOTIVO: ok\nRESUMO: ok"}}]
        }
        mock_post.return_value = mock_response

        with patch.dict("os.environ", {"GROQ_API_KEY": "fake-key"}):
            resposta = analisar_vaga("Assunto", "Corpo")
            self.assertIn("INTERESSANTE: SIM", resposta)
            url_chamada = mock_post.call_args[0][0]
            self.assertIn("groq.com", url_chamada)
            mock_post.assert_called_once()

    def test_analisar_vaga_sem_api_key_levanta_erro(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(Exception):
                analisar_vaga("Assunto", "Corpo")

    @patch("main.app.time.sleep", return_value=None)
    @patch("main.app.requests.post")
    def test_analisar_vaga_faz_retry_em_rate_limit(self, mock_post, mock_sleep):
        resposta_429 = MagicMock()
        resposta_429.status_code = 429

        resposta_ok = MagicMock()
        resposta_ok.status_code = 200
        resposta_ok.json.return_value = {
            "choices": [{"message": {"content": "INTERESSANTE: SIM\nMOTIVO: ok\nRESUMO: ok"}}]
        }

        mock_post.side_effect = [resposta_429, resposta_ok]

        with patch.dict("os.environ", {"GROQ_API_KEY": "fake-key"}):
            resposta = analisar_vaga("Assunto", "Corpo")
            self.assertIn("INTERESSANTE: SIM", resposta)
            self.assertEqual(mock_post.call_count, 2)
            mock_sleep.assert_called_once()

    @patch("main.app.requests.post")
    def test_enviar_telegram_chamada_correta(self, mock_post):
        with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "12345", "TELEGRAM_CHAT_ID": "67890"}):
            enviar_telegram("Mensagem de teste")
            mock_post.assert_called_once()

            # Verifica se o endpoint e o payload foram montados adequadamente
            url_chamada = mock_post.call_args[0][0]
            payload = mock_post.call_args[1]["data"]
            self.assertIn("bot12345/sendMessage", url_chamada)
            self.assertEqual(payload["text"], "Mensagem de teste")


if __name__ == "__main__":
    unittest.main()
