"""
用户中心模块测试
"""
import pytest
import json
import io
from datetime import datetime, timedelta, timezone
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User, TokenRecord
from app.models.dining import MenuAnalysis
from app.models.travel import TravelPlan
from app.core.security import verify_password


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
        assert sorted(data["allergies"]) == sorted(["海鲜", "花生", "麸质"])
        assert sorted(data["dietary_preferences"]) == sorted(["素食", "少油少盐", "控糖"])
        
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
        # Arrange - 设置昨天已签到（naive UTC，与 DB TIMESTAMP WITHOUT TIME ZONE 一致）
        _naive = datetime.now(timezone.utc).replace(tzinfo=None)
        test_user.last_signin_date = _naive - timedelta(days=1)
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
        # Arrange - 设置3天前签到（naive UTC）
        _naive = datetime.now(timezone.utc).replace(tzinfo=None)
        test_user.last_signin_date = _naive - timedelta(days=3)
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
        # Arrange - 今天已签到（naive UTC）
        test_user.last_signin_date = datetime.now(timezone.utc).replace(tzinfo=None)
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
        assert response.status_code == 200
        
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
        # Arrange - 创建一些记录（naive UTC，与 TokenRecord DateTime 一致）
        base_time = datetime.now(timezone.utc).replace(tzinfo=None)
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


# ===== 密码管理测试 =====
class TestPasswordManagement:
    """密码管理测试"""
    
    @pytest.mark.asyncio
    async def test_change_password_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试成功修改密码"""
        # Arrange
        password_data = {
            "old_password": "password123",
            "new_password": "newpassword456"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/password",
            json=password_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "密码修改成功" in data["message"]
        
        # 验证数据库中的密码已更新
        await test_db.refresh(test_user)
        assert verify_password("newpassword456", test_user.hashed_password)
        assert not verify_password("password123", test_user.hashed_password)
    
    @pytest.mark.asyncio
    async def test_change_password_wrong_old_password(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试旧密码错误"""
        # Arrange
        password_data = {
            "old_password": "wrongpassword",
            "new_password": "newpassword456"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/password",
            json=password_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 400
        assert "旧密码错误" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_change_password_same_password(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试新旧密码相同"""
        # Arrange
        password_data = {
            "old_password": "password123",
            "new_password": "password123"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/password",
            json=password_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 400
        assert "新密码不能与旧密码相同" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_change_password_unauthorized(self, client: AsyncClient):
        """测试未授权修改密码"""
        # Arrange
        password_data = {
            "old_password": "password123",
            "new_password": "newpassword456"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/password",
            json=password_data
        )
        
        # Assert
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_reset_password_success(
        self,
        client: AsyncClient,
        test_user: User,
        test_db: AsyncSession
    ):
        """测试重置密码（简化版本）"""
        # Arrange
        reset_data = {
            "username": "testuser",
            "email": "test@example.com"
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/password/reset",
            json=reset_data
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "密码重置" in data["message"]
    
    @pytest.mark.asyncio
    async def test_reset_password_user_not_found(self, client: AsyncClient):
        """测试用户不存在"""
        # Arrange
        reset_data = {
            "username": "nonexistent",
            "email": "test@example.com"
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/password/reset",
            json=reset_data
        )
        
        # Assert
        assert response.status_code == 404
        assert "用户不存在" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_reset_password_email_mismatch(
        self,
        client: AsyncClient,
        test_user: User
    ):
        """测试邮箱不匹配"""
        # Arrange
        reset_data = {
            "username": "testuser",
            "email": "wrong@example.com"
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/password/reset",
            json=reset_data
        )
        
        # Assert
        assert response.status_code == 404
        assert "用户不存在或邮箱不匹配" in response.json()["detail"]


# ===== 统计数据测试 =====
class TestUserStats:
    """用户统计数据测试"""
    
    @pytest.mark.asyncio
    async def test_get_user_stats_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试获取用户统计数据"""
        # Arrange - 创建一些测试数据
        # Token 记录
        token_records = [
            TokenRecord(
                user_id=test_user.id,
                amount=50,
                balance_after=550,
                transaction_type="signin",
                description="签到"
            ),
            TokenRecord(
                user_id=test_user.id,
                amount=-10,
                balance_after=540,
                transaction_type="menu_recognition",
                description="菜单识别"
            ),
            TokenRecord(
                user_id=test_user.id,
                amount=-50,
                balance_after=490,
                transaction_type="travel_planning",
                description="行程规划"
            ),
        ]
        for record in token_records:
            test_db.add(record)
        
        # 菜单分析记录
        menu_analysis = MenuAnalysis(
            user_id=test_user.id,
            dishes='["菜品1", "菜品2"]',
            tokens_used=10
        )
        test_db.add(menu_analysis)
        
        # 旅行规划记录
        travel_plan = TravelPlan(
            user_id=test_user.id,
            title="测试行程",
            destination="北京",
            itinerary='{"day1": "行程1"}',
            tokens_used=50
        )
        test_db.add(travel_plan)
        
        await test_db.commit()
        
        # Act
        response = await client.get("/api/v1/user/stats", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == test_user.id
        assert data["username"] == "testuser"
        
        # 验证 Token 统计
        token_stats = data["token_stats"]
        assert token_stats["total_earned"] == 50
        assert token_stats["total_spent"] == 60  # 10 + 50
        assert token_stats["current_balance"] == test_user.token_balance
        assert token_stats["transaction_count"] == 3
        
        # 验证签到统计
        signin_stats = data["signin_stats"]
        assert signin_stats["streak_days"] == test_user.signin_streak
        assert signin_stats["total_signins"] == 1
        
        # 验证使用统计
        usage_stats = data["usage_stats"]
        assert usage_stats["menu_recognition_count"] == 1
        assert usage_stats["travel_planning_count"] == 1
    
    @pytest.mark.asyncio
    async def test_get_user_stats_empty_data(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试空数据时的统计"""
        # Act
        response = await client.get("/api/v1/user/stats", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        
        token_stats = data["token_stats"]
        assert token_stats["total_earned"] == 0
        assert token_stats["total_spent"] == 0
        assert token_stats["transaction_count"] == 0
        
        usage_stats = data["usage_stats"]
        assert usage_stats["menu_recognition_count"] == 0
        assert usage_stats["travel_planning_count"] == 0
    
    @pytest.mark.asyncio
    async def test_get_user_stats_unauthorized(self, client: AsyncClient):
        """测试未授权获取统计数据"""
        # Act
        response = await client.get("/api/v1/user/stats")
        
        # Assert
        assert response.status_code == 401


# ===== 用户偏好测试 =====
class TestUserPreferences:
    """用户偏好测试"""
    
    @pytest.mark.asyncio
    async def test_get_preferences_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试获取用户偏好"""
        # Arrange - 设置用户偏好
        test_user.allergies = json.dumps(["海鲜", "花生"], ensure_ascii=False)
        test_user.dietary_preferences = json.dumps(["素食", "少油"], ensure_ascii=False)
        await test_db.commit()
        
        # Act
        response = await client.get("/api/v1/user/preferences", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert sorted(data["allergies"]) == sorted(["海鲜", "花生"])
        assert sorted(data["dietary_preferences"]) == sorted(["素食", "少油"])
    
    @pytest.mark.asyncio
    async def test_get_preferences_empty(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试获取空偏好"""
        # Act
        response = await client.get("/api/v1/user/preferences", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["allergies"] is None
        assert data["dietary_preferences"] is None
    
    @pytest.mark.asyncio
    async def test_update_preferences_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试更新用户偏好"""
        # Arrange
        update_data = {
            "allergies": ["海鲜", "花生", "麸质"],
            "dietary_preferences": ["素食", "少油少盐", "控糖"]
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/preferences",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert sorted(data["allergies"]) == sorted(["海鲜", "花生", "麸质"])
        assert sorted(data["dietary_preferences"]) == sorted(["素食", "少油少盐", "控糖"])
        
        # 验证数据库
        await test_db.refresh(test_user)
        assert sorted(json.loads(test_user.allergies)) == sorted(["海鲜", "花生", "麸质"])
        assert sorted(json.loads(test_user.dietary_preferences)) == sorted(["素食", "少油少盐", "控糖"])
    
    @pytest.mark.asyncio
    async def test_update_preferences_partial(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试部分更新偏好"""
        # Arrange - 先设置一些偏好
        test_user.allergies = json.dumps(["海鲜"], ensure_ascii=False)
        await test_db.commit()
        
        # Act - 只更新 dietary_preferences
        update_data = {
            "dietary_preferences": ["素食"]
        }
        response = await client.put(
            "/api/v1/user/preferences",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["allergies"] == ["海鲜"]  # 保持不变
        assert data["dietary_preferences"] == ["素食"]  # 已更新
    
    @pytest.mark.asyncio
    async def test_update_preferences_unauthorized(self, client: AsyncClient):
        """测试未授权更新偏好"""
        # Arrange
        update_data = {
            "allergies": ["海鲜"]
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/preferences",
            json=update_data
        )
        
        # Assert
        assert response.status_code == 401


# ===== 用户设置测试 =====
class TestUserSettings:
    """用户设置测试"""
    
    @pytest.mark.asyncio
    async def test_get_settings_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试获取用户设置"""
        # Act
        response = await client.get("/api/v1/user/settings", headers=auth_headers)
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["nickname"] == "测试用户"
        assert data["is_active"] is True
    
    @pytest.mark.asyncio
    async def test_update_settings_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试更新用户设置"""
        # Arrange
        update_data = {
            "email": "newemail@example.com",
            "nickname": "新昵称"
        }
        
        # Act
        response = await client.put(
            "/api/v1/user/settings",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "newemail@example.com"
        assert data["nickname"] == "新昵称"
        
        # 验证数据库
        await test_db.refresh(test_user)
        assert test_user.email == "newemail@example.com"
        assert test_user.nickname == "新昵称"
    
    @pytest.mark.asyncio
    async def test_update_settings_partial(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试部分更新设置"""
        # Arrange
        original_email = test_user.email
        
        # Act - 只更新昵称
        update_data = {
            "nickname": "只更新昵称"
        }
        response = await client.put(
            "/api/v1/user/settings",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == original_email  # 保持不变
        assert data["nickname"] == "只更新昵称"  # 已更新
    
    @pytest.mark.asyncio
    async def test_update_settings_duplicate_email(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试邮箱已被其他用户使用"""
        # Arrange - 创建另一个用户
        other_user = User(
            username="otheruser",
            email="other@example.com",
            hashed_password="hashed",
            token_balance=500
        )
        test_db.add(other_user)
        await test_db.commit()
        
        # Act - 尝试使用已存在的邮箱
        update_data = {
            "email": "other@example.com"
        }
        response = await client.put(
            "/api/v1/user/settings",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 400
        assert "该邮箱已被其他用户使用" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_update_settings_same_email(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试使用相同邮箱（应该成功）"""
        # Arrange
        original_email = test_user.email
        
        # Act
        update_data = {
            "email": original_email
        }
        response = await client.put(
            "/api/v1/user/settings",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_get_settings_unauthorized(self, client: AsyncClient):
        """测试未授权获取设置"""
        # Act
        response = await client.get("/api/v1/user/settings")
        
        # Assert
        assert response.status_code == 401


# ===== 头像上传测试 =====
class TestAvatarUpload:
    """头像上传测试"""
    
    @pytest.mark.asyncio
    async def test_upload_avatar_success(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试成功上传头像"""
        # Arrange - 创建一个简单的图片文件（PNG格式，1x1像素）
        # 这是一个最小的有效PNG文件
        png_data = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
            b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00'
            b'\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        
        files = {
            "file": ("avatar.png", io.BytesIO(png_data), "image/png")
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/avatar",
            files=files,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "头像上传成功" in data["message"]
        assert data["avatar_url"].startswith("/static/avatars/")
        assert data["avatar_url"].endswith(".png")
        
        # 验证数据库
        await test_db.refresh(test_user)
        assert test_user.avatar_url == data["avatar_url"]
    
    @pytest.mark.asyncio
    async def test_upload_avatar_invalid_file_type(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试不支持的文件类型"""
        # Arrange
        files = {
            "file": ("document.pdf", io.BytesIO(b"fake pdf content"), "application/pdf")
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/avatar",
            files=files,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 400
        assert "不支持的文件类型" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_upload_avatar_file_too_large(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict
    ):
        """测试文件过大"""
        # Arrange - 创建超过5MB的文件
        large_data = b"x" * (6 * 1024 * 1024)  # 6MB
        files = {
            "file": ("large.png", io.BytesIO(large_data), "image/png")
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/avatar",
            files=files,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 400
        assert "文件大小超过 5MB 限制" in response.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_upload_avatar_unauthorized(self, client: AsyncClient):
        """测试未授权上传头像"""
        # Arrange
        png_data = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
            b'\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00'
            b'\x01\x00\x00\x05\x00\x01\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        files = {
            "file": ("avatar.png", io.BytesIO(png_data), "image/png")
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/avatar",
            files=files
        )
        
        # Assert
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_upload_avatar_jpeg_format(
        self,
        client: AsyncClient,
        test_user: User,
        auth_headers: dict,
        test_db: AsyncSession
    ):
        """测试上传JPEG格式头像"""
        # Arrange - 创建一个最小的JPEG文件
        # 这是一个最小的有效JPEG文件（1x1像素）
        jpeg_data = (
            b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00'
            b'\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08'
            b'\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e'
            b'\x1d\x1a\x1c\x1c $.\' ",#\x1c\x1c(7),01444\x1f\'9=82<.342\xff\xc0'
            b'\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x14\x00'
            b'\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x08'
            b'\xff\xc4\x00\x14\x10\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
            b'\x00\x00\x00\x00\x00\x00\xff\xda\x00\x08\x01\x01\x00\x00?\x00'
            b'\xaa\xff\xd9'
        )
        
        files = {
            "file": ("avatar.jpg", io.BytesIO(jpeg_data), "image/jpeg")
        }
        
        # Act
        response = await client.post(
            "/api/v1/user/avatar",
            files=files,
            headers=auth_headers
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["avatar_url"].endswith(".jpg")
        
        # 验证数据库
        await test_db.refresh(test_user)
        assert test_user.avatar_url.endswith(".jpg")
