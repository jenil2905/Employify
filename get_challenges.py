import requests
from bs4 import BeautifulSoup

url = "https://public-api.wordpress.com/wp/v2/sites/employifychallenges.wordpress.com/posts"

try:
    print("📡 Sending request to WordPress API...")
    response = requests.get(url)
    print("✅ Response status code:", response.status_code)

    if response.status_code == 200:
        posts = response.json()
        print("📦 Total posts found:", len(posts))

        for post in posts:
            title = post["title"]["rendered"]
            raw_content = post["content"]["rendered"]

            soup = BeautifulSoup(raw_content, "html.parser")
            content = soup.get_text()

            print("\n🔹 Title:", title)
            print("📘 Challenge:\n", content.strip())
            print("=" * 60)
    else:
        print("❌ Failed to fetch posts.")
        print("📜 Response content:", response.text)

except Exception as e:
    print("❗ Exception occurred:", str(e))
