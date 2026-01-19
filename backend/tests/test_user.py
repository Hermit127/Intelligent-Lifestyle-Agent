"""
用户中心模块测试
"""
import pytest
from datetime import datetime, timedelta
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User, TokenRecord


class TestUserProfile:
    """用户档案管理测试"""
    
    @pytest.mark.asyncio
    async def test_get_profile_success(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        """测试获取用户档案"""
        # Act
        response = await client.get("/api/v1/user/profile", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == test_user.id
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"
        assert data["nickname"] == "测试用户"
        assert data["token_balance"] == 500
        assert data["signin_streak"] == 0
        assert "created_at" in data
    
    @pytest.mark.asyncio
    async def test_get_profile_unauthorized(self, client: AsyncClient):
        """测试未授权访问"""
        # Act
        response = await client.get("/api/v1/user/profile")
        
        # Assert
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_get_profile_invalid_token(self, client: AsyncClient):
        """测试无效 Token"""
        # Act
        headers = {"Authorization": "Bearer invalid_token"}
        response = await client.get("/api/v1/user/profile", headers=headers)
        
        # Assert
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_update_profile_basic_info(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        """测试更新基础信息"""
        # Arrange
        update_data = {
            "nickname": "新昵称",
            "avatar_url": "https://example.com/avatar.jpg"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/profile", 
            json=update_data, 
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["nickname"] == "新昵称"
        assert data["avatar_url"] == "https://example.com/avatar.jpg"
    
    @pytest.mark.asyncio
    async def test_update_profile_health_info(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试更新健康档案"""
        # Arrange
        update_data = {
            "allergies": ["海鲜", "花生", "麸质"],
            "dietary_preferences": ["素食", "少油少盐", "控糖"]
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/profile", 
            json=update_data, 
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["allergies"] == ["海鲜", "花生", "麸质"]
        assert data["dietary_preferences"] == ["素食", "少油少盐", "控糖"]
        
        # 验证数据库中的数据
        await test_db.refresh(test_user)
        assert test_user.allergies is not None
        assert "海鲜" in test_user.allergies


class TestTokenBalance:
    """Token 余额测试"""
    
    @pytest.mark.asyncio
    async def test_get_token_balance(
        self, client: AsyncClient, test_user: User, auth_headers: dict
    ):
        """测试获取 Token 余额"""
        # Act
        response = await client.get("/api/v1/user/token/balance", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == test_user.id
        assert data["balance"] == 500
        assert "last_updated" in data
    
    @pytest.mark.asyncio
    async def test_balance_after_signin(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试签到后余额正确更新"""
        # Act - 先签到
        await client.post("/api/v1/user/signin", headers=auth_headers)
        
        # 获取余额
        response = await client.get("/api/v1/user/token/balance", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["balance"] == 550  # 500 + 50


class TestDailySignIn:
    """每日签到测试"""
    
    @pytest.mark.asyncio
    async def test_first_signin_success(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试首次签到成功"""
        # Act
        response = await client.post("/api/v1/user/signin", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["tokens_gained"] == 50
        assert data["new_balance"] == 550
        assert data["streak"] == 1
        assert "签到成功" in data["message"]
        
        # 验证数据库
        await test_db.refresh(test_user)
        assert test_user.token_balance == 550
        assert test_user.signin_streak == 1
        assert test_user.last_signin_date is not None
    
    @pytest.mark.asyncio
    async def test_consecutive_signin(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试连续签到"""
        # Arrange - 设置昨天已签到
        test_user.last_signin_date = datetime.utcnow() - timedelta(days=1)
        test_user.signin_streak = 5
        await test_db.commit()
        
        # Act
        response = await client.post("/api/v1/user/signin", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["streak"] == 6  # 连续天数递增
        assert data["new_balance"] == 550
    
    @pytest.mark.asyncio
    async def test_signin_reset_after_break(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试断签后重置"""
        # Arrange - 设置3天前签到
        test_user.last_signin_date = datetime.utcnow() - timedelta(days=3)
        test_user.signin_streak = 10
        await test_db.commit()
        
        # Act
        response = await client.post("/api/v1/user/signin", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["streak"] == 1  # 连续天数重置为1
    
    @pytest.mark.asyncio
    async def test_duplicate_signin_fails(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试重复签到失败"""
        # Arrange - 今天已签到
        test_user.last_signin_date = datetime.utcnow()
        await test_db.commit()
        
        # Act
        response = await client.post("/api/v1/user/signin", headers=auth_headers)
        
        # Assert
        assert response.status_code == 400
        assert "今天已经签到过了" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_signin_creates_token_record(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试签到创建 Token 记录"""
        # Act
        response = await client.post("/api/v1/user/signin", headers=auth_headers)
        user_id = response.json()
        
        # Assert - 查询记录
        result = await test_db.execute(
            select(TokenRecord).where(
                TokenRecord.user_id == test_user.id,
                TokenRecord.transaction_type == "signin"
            )
        )
        record = result.scalar_one_or_none()
        assert record is not None
        assert record.amount == 50
        assert record.balance_after == 550
        assert "每日签到" in record.description


class TestTokenRecords:
    """Token 消费记录测试"""
    
    @pytest.mark.asyncio
    async def test_get_token_records(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试获取记录列表"""
        # Arrange - 创建一些记录
        base_time = datetime.utcnow()
        records = [
            TokenRecord(
                user_id=test_user.id,
                amount=50,
                balance_after=550,
                transaction_type="signin",
                description="签到",
                created_at=base_time - timedelta(minutes=10)
            ),
            TokenRecord(
                user_id=test_user.id,
                amount=-10,
                balance_after=540,
                transaction_type="menu_recognition",
                description="菜单识别",
                created_at=base_time - timedelta(minutes=5)
            ),
            TokenRecord(
                user_id=test_user.id,
                amount=-50,
                balance_after=490,
                transaction_type="travel_planning",
                description="行程规划",
                created_at=base_time
            ),
        ]
        for record in records:
            test_db.add(record)
        await test_db.commit()
        
        # Act
        response = await client.get("/api/v1/user/token/records", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        # 验证按时间倒序
        assert data[0]["transaction_type"] == "travel_planning"
        assert data[1]["transaction_type"] == "menu_recognition"
        assert data[2]["transaction_type"] == "signin"
    
    @pytest.mark.asyncio
    async def test_token_records_pagination(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试分页功能"""
        # Arrange - 创建多条记录
        for i in range(25):
            record = TokenRecord(
                user_id=test_user.id,
                amount=10,
                balance_after=500 + (i + 1) * 10,
                transaction_type="test",
                description=f"测试记录{i}"
            )
            test_db.add(record)
        await test_db.commit()
        
        # Act - 限制返回10条
        response = await client.get(
            "/api/v1/user/token/records?limit=10", 
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 10
    
    @pytest.mark.asyncio
    async def test_token_record_content_integrity(
        self, 
        client: AsyncClient, 
        test_user: User, 
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试记录内容完整性"""
        # Arrange
        record = TokenRecord(
            user_id=test_user.id,
            amount=-10,
            balance_after=490,
            transaction_type="menu_recognition",
            description="菜单识别 -10"
        )
        test_db.add(record)
        await test_db.commit()
        
        # Act
        response = await client.get("/api/v1/user/token/records", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0
        
        record_data = data[0]
        assert "id" in record_data
        assert "amount" in record_data
        assert "balance_after" in record_data
        assert "transaction_type" in record_data
        assert "description" in record_data
        assert "created_at" in record_data
