import cloudscraper
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import os
import time
import datetime
import re

# 创建 CloudScraper 实例
scraper = cloudscraper.create_scraper()

# 定义需要抓取的 Handbook 章节
sections = [
    {"name": "PRIN_2A_The_Consumer_Duty", "url": "https://www.handbook.fca.org.uk/handbook/PRIN/2A/"},
    {"name": "PROD", "url": "https://www.handbook.fca.org.uk/handbook/PROD/"},
    {"name": "ICOBS", "url": "https://www.handbook.fca.org.uk/handbook/ICOBS/"},
    {"name": "MCOB", "url": "https://www.handbook.fca.org.uk/handbook/MCOB/"},
    {"name": "CONC", "url": "https://www.handbook.fca.org.uk/handbook/CONC/"},
    {"name": "BCOBS", "url": "https://www.handbook.fca.org.uk/handbook/BCOBS/"},
    {"name": "SUP", "url": "https://www.handbook.fca.org.uk/handbook/SUP/"},
    {"name": "PERG", "url": "https://www.handbook.fca.org.uk/handbook/PERG/"},
    {"name": "GEN", "url": "https://www.handbook.fca.org.uk/handbook/GEN/"},
    {"name": "Principle_12", "url": "https://www.handbook.fca.org.uk/handbook/PRIN/2A/1.html"},
    {"name": "COBS_Consumer_Duty_References", "url": "https://www.handbook.fca.org.uk/handbook/COBS/"},
    {"name": "DISP_Complaints", "url": "https://www.handbook.fca.org.uk/handbook/DISP/"},
    {"name": "SYSC_Consumer_Duty_Related", "url": "https://www.handbook.fca.org.uk/handbook/SYSC/"},
]

# URL 规范化，避免死循环
def normalize_url(url):
    parsed = urlparse(url)
    return parsed.scheme + "://" + parsed.netloc + parsed.path.rstrip('/')

# 抓取函数（带异常、耗时、页数打印）
def fetch_and_save_recursive(root_url, f_out, visited, page_counter, indent=0, depth=0, max_depth=5):
    norm_url = normalize_url(root_url)
    if norm_url in visited or depth > max_depth:
        return
    visited.add(norm_url)

    page_counter[0] += 1
    page_id = page_counter[0]
    start_time = time.time()
    print(" " * indent + f"→ [{page_id}] 抓取: {root_url} @ {datetime.datetime.now().strftime('%H:%M:%S')}")

    try:
        res = scraper.get(root_url, timeout=(5, 15))
        duration = time.time() - start_time
        if res.status_code != 200:
            print(" " * indent + f"× 页面无法访问: {root_url} → 状态码: {res.status_code}")
            return

        print(" " * indent + f"✓ 抓取成功（{duration:.2f} 秒）")

        soup = BeautifulSoup(res.text, "html.parser")

        title = soup.find("h1")
        if title:
            f_out.write("\n" + "="*80 + "\n")
            f_out.write(title.get_text(strip=True) + "\n")
            f_out.write("="*80 + "\n")

        paragraphs = soup.find_all("p")
        for p in paragraphs:
            text = p.get_text(" ", strip=True)

            # 删除开头的 '1'（或 2、3 等可能是段号的）
            text = re.sub(r'^(\d{1,2})\s+', '', text)

            # 拆粘连：字母 + 大写、数字夹杂等
            text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
            text = re.sub(r'(?<=[a-zA-Z])(\d+)', r' \1', text)
            text = re.sub(r'(\d+)(?=[a-zA-Z])', r'\1 ', text)
            text = re.sub(r'\s+', ' ', text).strip()

            if text:
                f_out.write(text + "\n")

        # 抓子链接
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if href.startswith("/handbook/") and not href.startswith("#"):
                # 限制只抓当前章节路径下的链接（避免跳去其他章节）
                if href.startswith(urlparse(root_url).path):
                    child_url = urljoin(root_url, href)
                    time.sleep(0.3)
                    fetch_and_save_recursive(child_url, f_out, visited, page_counter, indent + 2, depth + 1, max_depth)

    except Exception as e:
        print(" " * indent + f"× 抓取失败: {e} → {root_url}")

# 创建保存目录
output_dir = "FCA_Handbook_By_Section_Modified"
os.makedirs(output_dir, exist_ok=True)

# 主程序入口
if __name__ == "__main__":
    for section in sections:
        visited = set()
        page_counter = [0]  # 用列表传引用
        filename = os.path.join(output_dir, section["name"] + ".txt")
        print(f"\n📄 正在处理章节：{section['name']} → {filename}")
        with open(filename, "w", encoding="utf-8") as f_out:
            fetch_and_save_recursive(section["url"], f_out, visited, page_counter)
        print(f"✅ 已保存：{filename}（共抓取 {page_counter[0]} 页）")
