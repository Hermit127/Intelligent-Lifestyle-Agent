"""
认证模块测试
"""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User, TokenRecord
from app.core.security import verify_password


class TestRegister:
    """用户注册测试"""
    
    @pytest.mark.asyncio
    async def test_register_success(self, client: AsyncClient, test_db: AsyncSession):
        """测试成功注册"""
        # Arrange
        user_data = {
            "username": "newuser",
            "password": "password123",
            "email": "newuser@example.com"
        }
        
        # Act
        response = await client.post("/api/v1/auth/register", json=user_data)
        
        # Assert
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "newuser"
        assert data["email"] == "newuser@example.com"
        assert data["token_balance"] == 500
        assert "hashed_password" not in data  # 密码不应该返回
        
        # 验证数据库中的用户
        result = await test_db.execute(
            select(User).where(User.username == "newuser")
        )
        user = result.scalar_one_or_none()
        assert user is not None
        assert user.token_balance == 500
        
        # 验证密码已被哈希
        assert user.hashed_password != "password123"
        assert verify_password("password123", user.hashed_password)
    
    @pytest.mark.asyncio
    async def test_register_creates_gift_record(
        self, client: AsyncClient, test_db: AsyncSession
    ):
        """测试注册时创建新手礼包记录"""
        # Arrange
        user_data = {
            "username": "giftuser",
            "password": "password123"
        }
        
        # Act
        response = await client.post("/api/v1/auth/register", json=user_data)
        user_id = response.json()["id"]
        
        # Assert
        result = await test_db.execute(
            select(TokenRecord).where(
                TokenRecord.user_id == user_id,
                TokenRecord.transaction_type == "gift"
            )
        )
        record = result.scalar_one_or_none()
        assert record is not None
        assert record.amount == 500
        assert record.balance_after == 500
        assert "新用户注册礼包" in record.description
    
    @pytest.mark.asyncio
    async def test_register_duplicate_username(
        self, client: AsyncClient, test_user: User
    ):
        """测试用户名已存在"""
        # Arrange
        user_data = {
            "username": "testuser",  # 已存在的用户名
            "password": "password123"
        }
        
        # Act
        response = await client.post("/api/v1/auth/register", json=user_data)
        
        # Assert
        assert response.status_code == 400
        assert "用户名已存在" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_register_short_password(self, client: AsyncClient):
        """测试密码过短"""
        # Arrange
        user_data = {
            "username": "shortpw",
            "password": "12345"  # 少于6个字符
        }
        
        # Act
        response = await client.post("/api/v1/auth/register", json=user_data)
        
        # Assert
        assert response.status_code == 422  # Validation error

    @pytest.mark.asyncio
    async def test_register_missing_username(self, client: AsyncClient):
        """测试缺少用户名"""
        user_data = {"password": "password123"}
        response = await client.post("/api/v1/auth/register", json=user_data)
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_empty_body(self, client: AsyncClient):
        """测试空请求体"""
        response = await client.post("/api/v1/auth/register", json={})
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_username_too_short(self, client: AsyncClient):
        """测试用户名过短（小于3字符）"""
        user_data = {"username": "ab", "password": "password123"}
        response = await client.post("/api/v1/auth/register", json=user_data)
        assert response.status_code == 422


class TestLogin:
    """用户登录测试"""
    
    @pytest.mark.asyncio
    async def test_login_success(self, client: AsyncClient, test_user: User):
        """测试成功登录"""
        # Arrange
        login_data = {
            "username": "testuser",
            "password": "password123"
        }
        
        # Act
        response = await client.post("/api/v1/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert len(data["access_token"]) > 0
    
    @pytest.mark.asyncio
    async def test_login_user_not_found(self, client: AsyncClient):
        """测试用户名不存在"""
        # Arrange
        login_data = {
            "username": "nonexistent",
            "password": "password123"
        }
        
        # Act
        response = await client.post("/api/v1/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == 401
        assert "用户名或密码错误" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client: AsyncClient, test_user: User):
        """测试密码错误"""
        # Arrange
        login_data = {
            "username": "testuser",
            "password": "wrongpassword"
        }
        
        # Act
        response = await client.post("/api/v1/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == 401
        assert "用户名或密码错误" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_login_disabled_account(
        self, client: AsyncClient, test_user: User, test_db: AsyncSession
    ):
        """测试账号已被禁用"""
        # Arrange
        test_user.is_active = False
        await test_db.commit()
        
        login_data = {
            "username": "testuser",
            "password": "password123"
        }
        
        # Act
        response = await client.post("/api/v1/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == 403
        assert "账号已被禁用" in response.json()["detail"]
