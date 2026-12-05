"""Testes do arquivo morto reversivel (dados ficticios). Rodar: python -m unittest -v"""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import arquivo_morto as am

HOJE = dt.date(2026, 12, 5)
ITENS = [
    {"id": "t-001", "criado": "2026-11-01", "titulo": "revisar relatorio semanal"},
    {"id": "t-002", "criado": "2026-11-20", "titulo": "atualizar planilha de exemplo"},
    {"id": "t-003", "criado": "2026-12-04", "titulo": "responder pergunta de teste"},
    {"id": "t-004", "criado": "sem-data", "titulo": "item sem data fica na fila"},
]


class ArquivoMorto(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.fila = self.dir / "fila.json"
        am.gravar(self.fila, ITENS)
        self.bruto = self.fila.read_bytes()
        _, self.manifesto = am.caminhos(self.fila)

    def test_seco_nao_grava(self):
        self.assertEqual(am.cmd_seco(self.fila, 7, HOJE), 0)
        self.assertEqual(self.fila.read_bytes(), self.bruto)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["fila.json"])

    def test_aplicar_move_antigos_e_soma_fecha(self):
        self.assertEqual(am.cmd_aplicar(self.fila, 7, HOJE), 0)
        ficam = [i["id"] for i in am.ler(self.fila)]
        arquivo, _ = am.caminhos(self.fila)
        foram = [i["id"] for i in am.ler(arquivo)]
        self.assertEqual(ficam, ["t-003", "t-004"])
        self.assertEqual(foram, ["t-001", "t-002"])
        self.assertEqual(am.cmd_conferir(self.manifesto), 0)

    def test_desfazer_volta_byte_a_byte(self):
        am.cmd_aplicar(self.fila, 7, HOJE)
        self.assertEqual(am.cmd_desfazer(self.manifesto), 0)
        self.assertEqual(self.fila.read_bytes(), self.bruto)
        arquivo, _ = am.caminhos(self.fila)
        self.assertEqual(am.ler(arquivo), [])

    def test_conferir_pega_item_sumido(self):
        am.cmd_aplicar(self.fila, 7, HOJE)
        am.gravar(self.fila, am.ler(self.fila)[:1])  # alguem apagou um item depois
        self.assertEqual(am.cmd_conferir(self.manifesto), 1)

    def test_desfazer_recusa_backup_adulterado(self):
        am.cmd_aplicar(self.fila, 7, HOJE)
        m = json.loads(self.manifesto.read_text(encoding="utf-8"))
        (self.dir / m["backup"]).write_text('{"itens": []}', encoding="utf-8")
        self.assertEqual(am.cmd_desfazer(self.manifesto), 1)

    def test_aplicar_duas_vezes_recusa(self):
        am.cmd_aplicar(self.fila, 7, HOJE)
        self.assertEqual(am.cmd_aplicar(self.fila, 7, HOJE), 2)

    def test_fechar_libera_novo_ciclo(self):
        am.cmd_aplicar(self.fila, 7, HOJE)
        self.assertEqual(am.cmd_fechar(self.manifesto), 0)
        self.assertFalse(self.manifesto.exists())
        self.assertEqual(am.cmd_aplicar(self.fila, 0, HOJE + dt.timedelta(days=30)), 0)
        arquivo, _ = am.caminhos(self.fila)
        self.assertEqual(len(am.ler(arquivo)), 3)  # t-004 sem data fica
        self.assertEqual(am.cmd_desfazer(self.manifesto), 0)
        self.assertEqual(len(am.ler(arquivo)), 2)


if __name__ == "__main__":
    unittest.main()
