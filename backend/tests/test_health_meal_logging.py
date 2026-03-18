import pytest

from app.api.v1.endpoints.health import confirm_meal_record
from app.models.calorie_tracking import DailyCalorieRecord, MealRecord
from app.schemas.user import MealRecordCreate


class _ScalarResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class FakeUser:
    def __init__(self, user_id: int):
        self.id = user_id
        self.target_calories = 2000
        self.weight_kg = None
        self.height_cm = None
        self.gender = None
        self.birth_date = None
        self.activity_level = None


class FakeAsyncSession:
    def __init__(self, user: FakeUser):
        self.user = user
        self.daily_records = []
        self.meal_records = []
        self._id_counter = 1

    async def execute(self, query):
        sql = str(query).lower()
        if "from users" in sql:
            return _ScalarResult(self.user)
        if "from daily_calorie_records" in sql:
            record = self.daily_records[0] if self.daily_records else None
            return _ScalarResult(record)
        return _ScalarResult(None)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = self._id_counter
            self._id_counter += 1
        if isinstance(obj, DailyCalorieRecord):
            self.daily_records.append(obj)
        elif isinstance(obj, MealRecord):
            self.meal_records.append(obj)

    async def commit(self):
        return None

    async def refresh(self, _obj):
        return None


@pytest.mark.asyncio
async def test_confirm_meal_record_writes_meal_and_daily_totals():
    db = FakeAsyncSession(FakeUser(user_id=1))
    meal = MealRecordCreate(
        meal_type="lunch",
        nutrition_precision="estimated",
        nutrition_source="menu_analysis",
        dishes=[
            {
                "name": "鸡胸肉沙拉",
                "quantity": 1,
                "calories_kcal": 320,
                "protein_g": 32,
                "carbs_g": 18,
                "fat_g": 10,
                "fiber_g": 6,
                "sodium_mg": 420,
                "sugar_g": 5,
                "price": 38,
            }
        ],
        actual_cost=38,
    )

    response = await confirm_meal_record(meal=meal, user_id=1, db=db)
    meal_record = db.meal_records[0]
    daily_record = db.daily_records[0]

    assert response.meal_type == "lunch"
    assert response.nutrition_precision == "estimated"
    assert meal_record.total_calories == 320
    assert daily_record.consumed_calories == 320
    assert daily_record.consumed_protein_g == 32
    assert daily_record.consumed_carbs_g == 18
    assert daily_record.consumed_fat_g == 10
    assert daily_record.consumed_fiber_g == 6
    assert daily_record.consumed_sodium_mg == 420
    assert daily_record.consumed_sugar_g == 5
    assert daily_record.estimated_calories_total == 320
    assert daily_record.estimated_entry_count == 1


@pytest.mark.asyncio
async def test_confirm_meal_record_tracks_exact_vs_estimated_entries():
    db = FakeAsyncSession(FakeUser(user_id=1))
    estimated_meal = MealRecordCreate(
        meal_type="breakfast",
        nutrition_precision="estimated",
        dishes=[{"name": "燕麦杯", "calories_kcal": 180, "protein_g": 8, "carbs_g": 24, "fat_g": 4}],
    )
    exact_meal = MealRecordCreate(
        meal_type="dinner",
        nutrition_precision="exact",
        dishes=[{"name": "牛排", "calories_kcal": 420, "protein_g": 36, "carbs_g": 6, "fat_g": 28}],
    )

    await confirm_meal_record(meal=estimated_meal, user_id=1, db=db)
    await confirm_meal_record(meal=exact_meal, user_id=1, db=db)
    daily_record = db.daily_records[0]

    assert daily_record.consumed_calories == 600
    assert daily_record.estimated_calories_total == 180
    assert daily_record.exact_calories_total == 420
    assert daily_record.estimated_entry_count == 1
    assert daily_record.exact_entry_count == 1
