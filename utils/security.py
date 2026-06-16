"""
安全工具模块
"""
from fastapi import HTTPException, Request
from config import API_TOKEN

class Security:
    @staticmethod
    async def verify_token(request: Request) -> bool:
        """
        验证API Token
        """
        if not API_TOKEN:
            # 如果未配置Token，则跳过验证
            return True
        
        token = request.headers.get("Authorization")
        if not token:
            raise HTTPException(status_code=401, detail="未提供认证Token")
        
        # 支持 Bearer token 格式和直接 token 格式
        if token.startswith("Bearer "):
            token = token[7:]
        
        if token != API_TOKEN:
            raise HTTPException(status_code=401, detail="无效的认证Token")
        
        return True