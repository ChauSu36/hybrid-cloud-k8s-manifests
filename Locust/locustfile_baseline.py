from locust import HttpUser, task, between
from getpass import getpass
import uuid




class JobPortalBaseline(HttpUser):

    wait_time = between(2, 5)

    @task
    def test_login(self):

        payload = {
            "email": "test@gmail.com",
            "password": "123456"
        }

        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": f"BASELINE-{uuid.uuid4().hex[:8]}"
        }

        with self.client.post(
            "/auth/login",
            json=payload,
            headers=headers,
            name="POST /auth/login",
            timeout=10,
            allow_redirects=False,
            catch_response=True
        ) as response:

            if 200 <= response.status_code < 300:
                response.success()
            else:
                response.failure(
                    f"HTTP {response.status_code}"
                )