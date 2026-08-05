"""Small dependency-free-of-locust load probe for a running RelayRun API."""

# built-in
import argparse
import asyncio
import time

# third-party
import httpx2 as httpx


async def request(client: httpx.AsyncClient, url: str) -> bool:
    response = await client.get(url)
    return response.status_code == 200


async def run(base_url: str, requests: int, concurrency: int) -> None:
    semaphore = asyncio.Semaphore(concurrency)

    async with httpx.AsyncClient(timeout=5) as client:

        async def limited_request() -> bool:
            async with semaphore:
                return await request(client, f"{base_url}/health/live")

        started = time.perf_counter()
        results = await asyncio.gather(*(limited_request() for _ in range(requests)))
        elapsed = time.perf_counter() - started
    succeeded = sum(results)
    print(
        f"{succeeded}/{requests} succeeded in {elapsed:.2f}s ({requests / elapsed:.1f} req/s)"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--concurrency", type=int, default=10)
    arguments = parser.parse_args()
    asyncio.run(
        run(arguments.base_url.rstrip("/"), arguments.requests, arguments.concurrency)
    )
