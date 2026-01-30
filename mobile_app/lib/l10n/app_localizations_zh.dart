// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Chinese (`zh`).
class AppLocalizationsZh extends AppLocalizations {
  AppLocalizationsZh([String locale = 'zh']) : super(locale);

  @override
  String get appTitle => '智能生活服务助手';

  @override
  String get intelligentLifestyleAssistant => '智能生活助手';

  @override
  String hello(String name) {
    return '你好，$name！';
  }

  @override
  String get user => '用户';

  @override
  String get greetingLateNight => '夜深了，早点休息';

  @override
  String get greetingMorning => '早上好，开启美好一天';

  @override
  String get greetingNoon => '中午好，记得吃午饭';

  @override
  String get greetingAfternoon => '下午好，继续加油';

  @override
  String get greetingEvening => '晚上好，放松一下';

  @override
  String get coreFunctions => '核心功能';

  @override
  String get quickTools => '快速工具';

  @override
  String get intelligentDining => '智能餐饮助手';

  @override
  String get intelligentDiningDesc => '拍照识别菜单，获取健康建议';

  @override
  String get intelligentTravel => '智能出行助手';

  @override
  String get intelligentTravelDesc => '语音规划行程，轻松出游';

  @override
  String tokensPerUse(int tokens) {
    return '$tokens Tokens/次';
  }

  @override
  String get userCenter => '个人中心';

  @override
  String get dailySignin => '每日签到';

  @override
  String signinSuccess(int tokens, int streak) {
    return '签到成功！获得 $tokens Tokens，连续签到 $streak 天';
  }

  @override
  String get alreadySignedIn => '今天已经签到过了';

  @override
  String get login => '登录';

  @override
  String get register => '注册';

  @override
  String get username => '用户名';

  @override
  String get password => '密码';

  @override
  String get confirmPassword => '确认密码';

  @override
  String get email => '邮箱';

  @override
  String get loginButton => '登录';

  @override
  String get registerButton => '注册';

  @override
  String get noAccount => '还没有账号？';

  @override
  String get hasAccount => '已有账号？';

  @override
  String get goToRegister => '去注册';

  @override
  String get goToLogin => '去登录';

  @override
  String get loginSuccess => '登录成功';

  @override
  String get loginFailed => '登录失败';

  @override
  String get passwordIncorrect => '密码错误';

  @override
  String get registerSuccess => '注册成功';

  @override
  String get pleaseEnterUsername => '请输入用户名';

  @override
  String get pleaseEnterPassword => '请输入密码';

  @override
  String get pleaseEnterEmail => '请输入邮箱';

  @override
  String get passwordsNotMatch => '两次密码不一致';

  @override
  String get profile => '个人资料';

  @override
  String get nickname => '昵称';

  @override
  String get pleaseEnterNickname => '请输入昵称';

  @override
  String get height => '身高 (cm)';

  @override
  String get weight => '体重 (kg)';

  @override
  String get allergies => '过敏源';

  @override
  String get allergiesHint => '多个过敏源用逗号分隔';

  @override
  String get healthConditions => '健康状况';

  @override
  String get healthConditionsHint => '多个健康状况用逗号分隔';

  @override
  String get preferences => '饮食偏好';

  @override
  String get preferencesHint => '多个偏好用逗号分隔';

  @override
  String get save => '保存';

  @override
  String get saveSuccess => '保存成功';

  @override
  String get editProfile => '编辑资料';

  @override
  String get tokenBalance => 'Token余额';

  @override
  String get signout => '退出登录';

  @override
  String get confirmSignout => '确定要退出登录吗？';

  @override
  String get cancel => '取消';

  @override
  String get confirm => '确定';

  @override
  String get uploadPhoto => '上传照片';

  @override
  String get takePhoto => '拍照';

  @override
  String get chooseFromGallery => '从相册选择';

  @override
  String get analyzing => '分析中...';

  @override
  String get analyzeMenu => '分析菜单';

  @override
  String get analyzeResult => '分析结果';

  @override
  String get voiceInput => '语音输入';

  @override
  String get planTravel => '规划行程';

  @override
  String get travelResult => '行程结果';

  @override
  String get listening => '正在聆听...';

  @override
  String get startRecording => '开始录音';

  @override
  String get stopRecording => '停止录音';

  @override
  String get processing => '处理中...';

  @override
  String get error => '错误';

  @override
  String get retry => '重试';

  @override
  String get networkError => '网络错误，请稍后重试';

  @override
  String get language => '语言';

  @override
  String get languageSettings => '语言设置';

  @override
  String get chinese => '简体中文';

  @override
  String get english => 'English';

  @override
  String get switchLanguage => '切换语言';

  @override
  String get tokenRecords => 'Token 使用记录';

  @override
  String get noRecords => '暂无记录';

  @override
  String get tokenBalanceLabel => 'Token 余额';

  @override
  String get dailySigninReward => '每日签到 +50 Tokens';

  @override
  String consecutiveSignin(int days) {
    return '已连续签到 $days 天';
  }

  @override
  String balance(int balance) {
    return '余额: $balance';
  }

  @override
  String get basicInfo => '基础信息';

  @override
  String get nicknameLabel => '昵称';

  @override
  String get nicknameHint => '给自己起个好听的昵称吧';

  @override
  String get allergiesLabel => '过敏源';

  @override
  String get allergiesDesc => '选择您的过敏源，AI 将在菜单识别时自动提醒';

  @override
  String get preferencesLabel => '饮食偏好';

  @override
  String get preferencesDesc => '选择您的饮食偏好，获得更精准的推荐';

  @override
  String get saveSettings => '保存设置';

  @override
  String get saving => '保存中...';

  @override
  String get alreadySignedInToday => '今天已经签到过了';

  @override
  String get scanMenu => '拍摄或上传菜单图片';

  @override
  String get scanMenuDesc => 'AI 将为您识别菜品、分析营养、检测过敏原';

  @override
  String get selectHealthPreferences => '选择健康偏好（可选）';

  @override
  String get captureMenu => '拍摄菜单';

  @override
  String get chooseFromGalleryMenu => '从相册选择';

  @override
  String imageSelectionFailed(String error) {
    return '选择图片失败: $error';
  }

  @override
  String get selectMenuImage => '请先选择菜单图片';

  @override
  String analysisFailed(String error) {
    return '分析失败: $error';
  }

  @override
  String get analysisComplete => '分析完成！';

  @override
  String get startAnalysis => '开始分析（10 Tokens）';

  @override
  String get allergyWarnings => '过敏警告';

  @override
  String get recommendedForYou => '为您推荐';

  @override
  String get identifiedDishes => '识别到的菜品';

  @override
  String get recommended => '推荐';

  @override
  String calories(String cal) {
    return '热量: $cal kcal/份';
  }

  @override
  String get unknownDish => '未知菜品';

  @override
  String get describeTravelNeeds => '描述您的旅游需求';

  @override
  String get describeTravelNeedsDesc => 'AI 将为您规划详细行程、查询天气、推荐景点';

  @override
  String get yourNeeds => '您的需求';

  @override
  String get needsPlaceholder => '例如：帮我规划周末去苏州的亲子游，不要太累...';

  @override
  String get generateItinerary => '生成行程（50 Tokens）';

  @override
  String get generating => '正在生成中...';

  @override
  String planningFailed(String error) {
    return '规划失败: $error';
  }

  @override
  String get planningComplete => '行程规划完成！';

  @override
  String get enterTravelNeeds => '请输入您的旅游需求';

  @override
  String get trySaying => '试试这样说';

  @override
  String get itinerarySchedule => '行程安排';

  @override
  String get travelTips => '旅游小贴士';

  @override
  String get aiPoweredLife => 'AI 驱动的智能生活';

  @override
  String get tokenTypeDailySignin => '每日签到';

  @override
  String get tokenTypeMenuRecognition => '菜单识别';

  @override
  String get tokenTypeTravelPlanning => '旅游规划';

  @override
  String get tokenTypeGift => '系统赠送';

  @override
  String get tokenTypeOther => '其他';

  @override
  String get allergySeafood => '海鲜';

  @override
  String get allergyPeanuts => '花生';

  @override
  String get allergyGluten => '麸质';

  @override
  String get allergyEggs => '蛋类';

  @override
  String get allergyDairy => '奶制品';

  @override
  String get allergyNuts => '坚果';

  @override
  String get allergySoy => '大豆';

  @override
  String get prefVegetarian => '素食';

  @override
  String get prefLowSugar => '低糖';

  @override
  String get prefLowFat => '低脂';

  @override
  String get prefLowSalt => '低盐';

  @override
  String get prefHighProtein => '高蛋白';

  @override
  String get prefNoSpicy => '无辣';

  @override
  String get healthTagLowOilSalt => '少油少盐';

  @override
  String get healthTagSugarControl => '控糖';

  @override
  String get healthTagLowFat => '低脂';

  @override
  String get healthTagHighProtein => '高蛋白';

  @override
  String get healthTagVegetarian => '素食';

  @override
  String get travelExample1 => '• 帮我规划一个杭州三日游，喜欢自然风光';

  @override
  String get travelExample2 => '• 周末带孩子去上海迪士尼，需要详细攻略';

  @override
  String get travelExample3 => '• 下周去成都，想吃美食、看熊猫';

  @override
  String get changeAvatar => '更换头像';

  @override
  String get removeAvatar => '移除头像';

  @override
  String get avatarUpdated => '头像已更新';

  @override
  String get avatarRemoved => '头像已移除';

  @override
  String get calorieCalculator => '卡路里计算器';

  @override
  String get healthProfile => '健康档案';

  @override
  String get nearbyRestaurants => '附近餐厅';

  @override
  String get emergencyServices => '紧急服务';

  @override
  String get travelHistory => '旅游规划历史';

  @override
  String get travelHistoryDesc => '查看以往的旅游规划记录';

  @override
  String get healthProfileDesc => '管理身体数据和卡路里目标';

  @override
  String get calorieCalculatorDesc => '计算每日卡路里需求';

  @override
  String get inputMode => '输入方式';

  @override
  String get photoRecognition => '拍照识别';

  @override
  String get manualInput => '手动输入';

  @override
  String get inputDishes => '输入菜品';

  @override
  String get dishesHint => '例如：\n宫保鸡丁\n清蒸鲈鱼\n西红柿炒蛋\n米饭';

  @override
  String get preferencesHintShort => '例如：少油少盐、控糖、高蛋白、素食';

  @override
  String get recommendationMode => '推荐模式';

  @override
  String get explorerMode => '尝鲜模式';

  @override
  String get explorerSubtitle => '特色创新';

  @override
  String get recommendedMode => '推荐模式';

  @override
  String get recommendedSubtitle => '基于偏好';

  @override
  String get balancedMode => '平衡模式';

  @override
  String get balancedSubtitle => '推荐';

  @override
  String get todayStatus => '今天的状态（选填）';

  @override
  String get statusHint => '例如：训练日、熬夜、工作繁忙';

  @override
  String get budgetAndCalories => '预算和热量管理（选填）';

  @override
  String get mealBudget => '本餐预算（元）';

  @override
  String get targetCalories => '目标卡路里';

  @override
  String get selectedDishes => '已选择菜品';

  @override
  String get totalCalories => '总卡路里';

  @override
  String get addToTodayCalories => '添加到今日卡路里';

  @override
  String get adding => '添加中...';

  @override
  String addCaloriesSuccess(String cal) {
    return '✅ 已添加 $cal 卡路里到今日记录';
  }

  @override
  String addCaloriesFailed(String error) {
    return '添加失败: $error';
  }

  @override
  String get pleaseEnterDishName => '请输入菜品名称';

  @override
  String get refresh => '刷新';

  @override
  String get close => '关闭';

  @override
  String get weather => '天气';

  @override
  String get target => '目标';

  @override
  String get consumed => '已摄入';

  @override
  String get remaining => '剩余';

  @override
  String get overTarget => '超出';

  @override
  String get learningModeOn => '学习模式已开启';

  @override
  String get normalMode => '普通模式';

  @override
  String get viewAnalysisProcess => '查看分析思考过程';

  @override
  String get gotIt => '知道了';

  @override
  String get todayCalories => '今日卡路里';

  @override
  String get recommendationReason => '推荐说明';

  @override
  String get budgetAnalysis => '预算分析';

  @override
  String get budget => '预算';

  @override
  String get estimatedCost => '预计花费';

  @override
  String get remainingOrOver => '剩余/超出';

  @override
  String get calorieAnalysis => '卡路里分析';

  @override
  String get dishCalorieDetail => '菜品卡路里明细';

  @override
  String get calorieCalculatorTitle => '计算您的每日卡路里需求';

  @override
  String get bmrFormula => '基于科学的Mifflin-St Jeor公式';

  @override
  String get heightCm => '身高（厘米）';

  @override
  String get heightHint => '例如：175';

  @override
  String get pleaseEnterHeight => '请输入身高';

  @override
  String get invalidHeight => '请输入有效的身高（50-300厘米）';

  @override
  String get weightKg => '体重（公斤）';

  @override
  String get weightHint => '例如：70';

  @override
  String get pleaseEnterWeight => '请输入体重';

  @override
  String get invalidWeight => '请输入有效的体重（20-500公斤）';

  @override
  String get age => '年龄';

  @override
  String get ageHint => '例如：30';

  @override
  String get pleaseEnterAge => '请输入年龄';

  @override
  String get invalidAge => '请输入有效的年龄（1-150岁）';

  @override
  String get gender => '性别';

  @override
  String get male => '男';

  @override
  String get female => '女';

  @override
  String get activityLevel => '活动水平';

  @override
  String get activitySedentary => '久坐（很少运动）';

  @override
  String get activityLight => '轻度活动（每周1-3天）';

  @override
  String get activityModerate => '中度活动（每周3-5天）';

  @override
  String get activityActive => '高度活动（每周6-7天）';

  @override
  String get activityVeryActive => '非常活跃（每天运动）';

  @override
  String get calculating => '计算中...';

  @override
  String get calculateCalories => '计算卡路里';

  @override
  String get dailyEnergyExpenditure => '每日能量消耗';

  @override
  String get bmiTitle => 'BMI 身体质量指数';

  @override
  String get bmr => '基础代谢率 (BMR)';

  @override
  String get bmrDesc => '静息状态下的能量消耗';

  @override
  String get tdee => '总日消耗 (TDEE)';

  @override
  String get recommendedDailyIntake => '推荐每日摄入';

  @override
  String get weightLossGoal => '减重目标';

  @override
  String get maintainWeight => '维持体重';

  @override
  String get weightGainGoal => '增重目标';

  @override
  String get saveToHealthProfile => '保存到健康档案';

  @override
  String calculationFailed(String error) {
    return '计算失败: $error';
  }

  @override
  String get savedToProfile => '已保存到健康档案';

  @override
  String saveFailed(String error) {
    return '保存失败: $error';
  }

  @override
  String get underweight => '偏瘦';

  @override
  String get normal => '正常';

  @override
  String get overweight => '偏胖';

  @override
  String get obese => '肥胖';

  @override
  String get voiceAssistant => '语音助手';

  @override
  String get emergencyServicesTitle => '紧急服务';

  @override
  String get emergencyRecommendation => '紧急服务推荐';

  @override
  String get emergencyDesc => '描述您的紧急情况，我会快速为您找到附近的服务点';

  @override
  String get restaurantRecommendation => '餐厅推荐';

  @override
  String get routePlanning => '路线规划';

  @override
  String get hotelRecommendation => '酒店推荐';

  @override
  String get sick => '生病';

  @override
  String get trainingDay => '训练日';

  @override
  String get dinnerParty => '聚餐';

  @override
  String get stayUpLate => '熬夜';

  @override
  String get exam => '考试';

  @override
  String get busyWork => '工作繁忙';

  @override
  String get keyFactors => '关键考虑因素';

  @override
  String get healthTips => '健康建议';

  @override
  String get estimatedIntake => '预计摄入';

  @override
  String get estimatedSpend => '预计花费';

  @override
  String get analysisInsights => '分析洞察';

  @override
  String get temperature => '温度';

  @override
  String get humidity => '湿度';

  @override
  String get windDirection => '风向';

  @override
  String get windPower => '风力';

  @override
  String get updateTime => '更新时间';

  @override
  String get unknown => '未知';

  @override
  String get needMicPermission => '需要麦克风权限';

  @override
  String get recording => '正在录音…';

  @override
  String recordFailed(String error) {
    return '录音失败: $error';
  }

  @override
  String get recognizing => '识别中…';

  @override
  String get noSpeechRecognized => '未识别到语音（请确保录音清晰、时长≥2秒，或直接输入文字）';

  @override
  String get sttUnavailable => '语音识别暂不可用（请检查网络或直接输入文字）';

  @override
  String stopRecordFailed(String error) {
    return '结束录音失败: $error';
  }

  @override
  String get responseFormatError => '响应格式异常，请重试';

  @override
  String get noActionRecognized => '未识别到操作';

  @override
  String requestFailed(String error) {
    return '请求失败: $error';
  }

  @override
  String get voiceInputHint => '说出或输入指令，如：打开餐饮、签到、规划北京5日游';

  @override
  String get stopAndRecognize => '停止并识别';

  @override
  String get record => '录音';

  @override
  String get send => '发送';

  @override
  String get explorerModeSelected => '已选择尝鲜模式：将推荐特色创新菜品';

  @override
  String get recommendedModeSelected => '已选择推荐模式：将严格根据您的偏好推荐';

  @override
  String get balancedModeSelected => '已选择平衡模式：综合考虑口味和营养';

  @override
  String overTargetPercent(Object p) {
    return '已超出目标 $p%';
  }

  @override
  String completedPercent(Object p) {
    return '已完成 $p%';
  }

  @override
  String reachedTargetPercent(Object p) {
    return '已达目标的 $p%';
  }

  @override
  String loadFailed(String error) {
    return '加载失败: $error';
  }

  @override
  String bmrPerDay(Object bmr) {
    return '基础代谢: $bmr kcal/天';
  }

  @override
  String tdeePerDay(Object tdee) {
    return '总日消耗: $tdee kcal/天';
  }

  @override
  String get birthDate => '出生日期';

  @override
  String get pleaseSelect => '请选择';

  @override
  String get activityIntensity => '日常活动强度';

  @override
  String get targetSettingsOptional => '目标设置（选填）';

  @override
  String get targetDailyCalories => '目标每日卡路里';

  @override
  String get targetCaloriesHelper => '如不填写，系统将根据您的活动水平自动计算';

  @override
  String get invalidCalories => '请输入有效的卡路里（800-5000）';

  @override
  String get saveHealthProfile => '保存健康档案';

  @override
  String get healthBasicInfo => '基本信息';

  @override
  String get describeEmergencySituation => '请描述您的紧急情况';

  @override
  String get cannotGetLocation => '无法获取位置信息';

  @override
  String get describeYourSituation => '描述您的情况';

  @override
  String get emergencySituationHint => '例如：我生病了，需要找医院\n或者：手机没电了，想买充电宝';

  @override
  String get searching => '搜索中...';

  @override
  String get findServices => '查找服务';

  @override
  String get currentLocation => '当前位置';

  @override
  String recommendFailed(String error) {
    return '推荐失败: $error';
  }

  @override
  String get imSick => '我生病了';

  @override
  String get phoneLowBattery => '手机没电';

  @override
  String get carNoGas => '车没油了';

  @override
  String get buyMedicine => '买药';

  @override
  String get enterDietaryNeeds => '请输入您的饮食需求';

  @override
  String get smartRestaurantRecommend => '智能餐厅推荐';

  @override
  String get restaurantRecommendDesc => '告诉我您想吃什么，我会为您推荐附近合适的餐厅';

  @override
  String get yourDietaryNeeds => '您的饮食需求';

  @override
  String get restaurantHint => '例如：想吃火锅，预算100左右\n或者：清淡的餐厅，适合多人聚餐';

  @override
  String get findRestaurants => '查找餐厅';

  @override
  String get recommending => '推荐中...';

  @override
  String get travelPlanning => '旅游规划';

  @override
  String get selectScheme => '选择生成方案';

  @override
  String get smartRecommend => '智能推荐';

  @override
  String get smartRecommendSubtitle => '根据天气自动选择';

  @override
  String get sunnyOnly50 => '仅晴天方案（50 Tokens）';

  @override
  String get sunnySubtitle => '适合户外活动';

  @override
  String get rainyOnly50 => '仅雨天方案（50 Tokens）';

  @override
  String get rainySubtitle => '室内活动为主';

  @override
  String get dualScheme100 => '双方案（100 Tokens）';

  @override
  String get dualSubtitle => '同时生成晴天和雨天方案';
}
