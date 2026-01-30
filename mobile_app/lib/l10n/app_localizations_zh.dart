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
}
