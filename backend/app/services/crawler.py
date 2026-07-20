import requests
from bs4 import BeautifulSoup

def crawl(url):
    response = requests.get(url, timeout=10)

    soup = BeautifulSoup(response.text, "html.parser")

    title = soup.title.string if soup.title else ""

    paragraphs = soup.find_all("p")

    content = ""

    for p in paragraphs:
        content += p.get_text() + "\n"

    return {
        "url": url,
        "title": title,
        "content": content
    }