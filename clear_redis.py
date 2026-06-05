"""Очистка Redis для тестирования"""
import asyncio
from config.settings import ConfigManager
from core.redis_client import RedisClient


async def clear_redis():
    """Очистка всех данных в Redis"""
    config = ConfigManager()
    
    client = RedisClient(
        host=config.redis_host,
        port=config.redis_port,
        password=config.redis_password,
        default_ttl=config.redis_default_ttl
    )
    
    await client.connect()
    await client.client.flushdb()
    print("✅ Redis очищен")
    
    await client.close()


if __name__ == "__main__":
    asyncio.run(clear_redis())
