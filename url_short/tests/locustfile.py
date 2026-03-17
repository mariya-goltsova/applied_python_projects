from locust import HttpUser, task, between
import random


class UrlShortUser(HttpUser):
    wait_time = between(1, 2)
    existing_codes = []
    @task(5)
    def create_link(self):
        response = self.client.post(
            "/links/shorten",
            json={
                "original_url": f"https://example.com/{random.randint(1, 1_000_000)}"
            }
        )
        if response.status_code == 200:
            data = response.json()
            short_url = data.get("short_url")
            if short_url:
                code = short_url.split("/")[-1]
                self.existing_codes.append(code)

    @task(2)
    def redirect_link(self):
        if not self.existing_codes:
            return
        code = random.choice(self.existing_codes)
        self.client.get(f"/{code}", allow_redirects=False)

    @task(1)
    def get_stats(self):
        if not self.existing_codes:
            return
        code = random.choice(self.existing_codes)
        self.client.get(f"/links/{code}/stats")

    @task(1)
    def search_link(self):
        url = f"https://example.com/{random.randint(1, 1_000_000)}"
        self.client.get("/links/search", params={"original_url": url})


class BurstCreateUser(HttpUser):
    wait_time = between(0.1, 0.5)
    @task
    def burst_create(self):
        self.client.post(
            "/links/shorten",
            json={
                "original_url": f"https://burst.com/{random.randint(1, 10_000_000)}"
            }
        )


class NoCacheUser(HttpUser):                                                                                                      
    wait_time = between(1, 2)                                                                                                     
                                                                                                                                
    def on_start(self):                                                                                                           
        r = self.client.post("/links/shorten", json={                                                                             
            "original_url": f"https://nocache.com/{random.randint(1, 1_000_000)}"
        })                                                                                                                        
        if r.status_code == 200:                                                                                                  
            self.code = r.json()["short_url"].split("/")[-1]                                                                      
                                                                                                                                
    @task                                                                                                                         
    def redirect_no_cache(self):
        if hasattr(self, "code"):                                                                                                 
            self.client.get(f"/{self.code}", allow_redirects=False)