import json
import os
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

# Páginas de legislação do CGIBS monitoradas
PAGINAS = {
    "Resoluções": "https://www.cgibs.gov.br/resolucoes",
    "Regulamentos": "https://www.cgibs.gov.br/regulamentos",
    "Portarias": "https://www.cgibs.gov.br/portarias",
    "Atos Conjuntos": "https://www.cgibs.gov.br/atos-conjuntos",
    "Atos Técnicos Conjuntos": "https://www.cgibs.gov.br/atos-tecnicos-conjuntos",
    "Portarias DIREX": "https://www.cgibs.gov.br/portarias-direx",
    "Relatórios": "https://www.cgibs.gov.br/relatorios",
}

ARQUIVO_ESTADO = "estado.json"
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def enviar_telegram(mensagem):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": mensagem,
        "disable_web_page_preview": True,
    }
    requests.post(url, data=payload, timeout=30)


def buscar_documentos():
    encontrados = {}
    erros = []

    for categoria, url in PAGINAS.items():
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            for link in soup.find_all("a", href=True):
                href = link["href"].strip()
                href_lower = href.lower()

                # Captura links de PDFs ou documentos publicados
                if ".pdf" in href_lower or "/upload/arquivos/" in href_lower:
                    url_completa = urljoin(url, href)
                    titulo = link.get_text(" ", strip=True) or "Documento sem título"
                    encontrados[url_completa] = {
                        "categoria": categoria,
                        "titulo": titulo,
                    }
        except Exception as e:
            erros.append(f"- {categoria}: {e}")

    return encontrados, erros


def main():
    atuais, erros = buscar_documentos()

    # Primeira execução: cria a base sem disparar alertas de documentos antigos
    if not os.path.exists(ARQUIVO_ESTADO):
        with open(ARQUIVO_ESTADO, "w", encoding="utf-8") as f:
            json.dump(atuais, f, ensure_ascii=False, indent=2)
        enviar_telegram(
            f"✅ Monitor do CGIBS ativado com sucesso!\n"
            f"Foram mapeados {len(atuais)} documentos já publicados.\n"
            f"A partir de amanhã, você receberá avisos apenas quando houver novidades."
        )
        return

    with open(ARQUIVO_ESTADO, "r", encoding="utf-8") as f:
        anteriores = json.load(f)

    novos = {url: info for url, info in atuais.items() if url not in anteriores}

    if novos:
        linhas = ["📄 Novos documentos publicados no CGIBS:\n"]
        for url, info in novos.items():
            linhas.append(f"• [{info['categoria']}] {info['titulo']}\n  {url}")

        # Envia em blocos caso haja muitos documentos no mesmo dia
        mensagem = "\n".join(linhas)
        for i in range(0, len(mensagem), 3800):
            enviar_telegram(mensagem[i : i + 3800])

        # Atualiza o arquivo de memória
        anteriores.update(novos)
        with open(ARQUIVO_ESTADO, "w", encoding="utf-8") as f:
            json.dump(anteriores, f, ensure_ascii=False, indent=2)

    if erros:
        enviar_telegram("⚠️ Algumas páginas do CGIBS falharam hoje:\n" + "\n".join(erros))


if __name__ == "__main__":
    main()
