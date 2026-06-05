import json
from typing import Optional, Set
import redis.asyncio as redis


class RedisClient:
    """Асинхронный клиент для Redis"""
    
    def __init__(self, host: str = "localhost", port: int = 6379, db: int = 0, password: str = None, default_ttl: int = 3600):
        self.host = host
        self.port = port
        self.db = db
        self.password = password
        self.default_ttl = default_ttl
        self.client: redis.Redis = None
    
    async def connect(self) -> None:
        """Подключение к Redis"""
        self.client = redis.Redis(
            host=self.host,
            port=self.port,
            db=self.db,
            password=self.password,
            decode_responses=True
        )
        # Проверка подключения
        await self.client.ping()
    
    async def set(self, key: str, value: str, ttl: Optional[int] = None) -> None:
        """Установка значения ключа с TTL"""
        if ttl is None:
            ttl = self.default_ttl
        
        await self.client.set(key, value, ex=ttl)
    
    async def get(self, key: str) -> Optional[str]:
        """Получение значения ключа"""
        return await self.client.get(key)
    
    async def sadd(self, key: str, *values: str, ttl: int = None) -> None:
        """Добавление элементов в множество"""
        if values:
            await self.client.sadd(key, *values)
        
        # Устанавливаем TTL для множества, если указан
        if ttl:
            await self.client.expire(key, ttl)
    
    async def smembers(self, key: str) -> Set[str]:
        """Получение всех элементов множества"""
        result = await self.client.smembers(key)
        return result if result else set()
    
    async def delete(self, key: str) -> None:
        """Удаление ключа"""
        await self.client.delete(key)
    
    async def close(self) -> None:
        """Закрытие подключения"""
        if self.client:
            await self.client.close()
