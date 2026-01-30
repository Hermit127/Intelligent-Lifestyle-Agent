import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_zh.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
      : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations? of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations);
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
    delegate,
    GlobalMaterialLocalizations.delegate,
    GlobalCupertinoLocalizations.delegate,
    GlobalWidgetsLocalizations.delegate,
  ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('zh')
  ];

  /// 应用标题
  ///
  /// In zh, this message translates to:
  /// **'智能生活服务助手'**
  String get appTitle;

  /// 智能生活助手标题
  ///
  /// In zh, this message translates to:
  /// **'智能生活助手'**
  String get intelligentLifestyleAssistant;

  /// 问候语
  ///
  /// In zh, this message translates to:
  /// **'你好，{name}！'**
  String hello(String name);

  /// 默认用户名
  ///
  /// In zh, this message translates to:
  /// **'用户'**
  String get user;

  /// No description provided for @greetingLateNight.
  ///
  /// In zh, this message translates to:
  /// **'夜深了，早点休息'**
  String get greetingLateNight;

  /// No description provided for @greetingMorning.
  ///
  /// In zh, this message translates to:
  /// **'早上好，开启美好一天'**
  String get greetingMorning;

  /// No description provided for @greetingNoon.
  ///
  /// In zh, this message translates to:
  /// **'中午好，记得吃午饭'**
  String get greetingNoon;

  /// No description provided for @greetingAfternoon.
  ///
  /// In zh, this message translates to:
  /// **'下午好，继续加油'**
  String get greetingAfternoon;

  /// No description provided for @greetingEvening.
  ///
  /// In zh, this message translates to:
  /// **'晚上好，放松一下'**
  String get greetingEvening;

  /// No description provided for @coreFunctions.
  ///
  /// In zh, this message translates to:
  /// **'核心功能'**
  String get coreFunctions;

  /// No description provided for @quickTools.
  ///
  /// In zh, this message translates to:
  /// **'快速工具'**
  String get quickTools;

  /// No description provided for @intelligentDining.
  ///
  /// In zh, this message translates to:
  /// **'智能餐饮助手'**
  String get intelligentDining;

  /// No description provided for @intelligentDiningDesc.
  ///
  /// In zh, this message translates to:
  /// **'拍照识别菜单，获取健康建议'**
  String get intelligentDiningDesc;

  /// No description provided for @intelligentTravel.
  ///
  /// In zh, this message translates to:
  /// **'智能出行助手'**
  String get intelligentTravel;

  /// No description provided for @intelligentTravelDesc.
  ///
  /// In zh, this message translates to:
  /// **'语音规划行程，轻松出游'**
  String get intelligentTravelDesc;

  /// No description provided for @tokensPerUse.
  ///
  /// In zh, this message translates to:
  /// **'{tokens} Tokens/次'**
  String tokensPerUse(int tokens);

  /// No description provided for @userCenter.
  ///
  /// In zh, this message translates to:
  /// **'个人中心'**
  String get userCenter;

  /// No description provided for @dailySignin.
  ///
  /// In zh, this message translates to:
  /// **'每日签到'**
  String get dailySignin;

  /// No description provided for @signinSuccess.
  ///
  /// In zh, this message translates to:
  /// **'签到成功！获得 {tokens} Tokens，连续签到 {streak} 天'**
  String signinSuccess(int tokens, int streak);

  /// No description provided for @alreadySignedIn.
  ///
  /// In zh, this message translates to:
  /// **'今天已经签到过了'**
  String get alreadySignedIn;

  /// No description provided for @login.
  ///
  /// In zh, this message translates to:
  /// **'登录'**
  String get login;

  /// No description provided for @register.
  ///
  /// In zh, this message translates to:
  /// **'注册'**
  String get register;

  /// No description provided for @username.
  ///
  /// In zh, this message translates to:
  /// **'用户名'**
  String get username;

  /// No description provided for @password.
  ///
  /// In zh, this message translates to:
  /// **'密码'**
  String get password;

  /// No description provided for @confirmPassword.
  ///
  /// In zh, this message translates to:
  /// **'确认密码'**
  String get confirmPassword;

  /// No description provided for @email.
  ///
  /// In zh, this message translates to:
  /// **'邮箱'**
  String get email;

  /// No description provided for @loginButton.
  ///
  /// In zh, this message translates to:
  /// **'登录'**
  String get loginButton;

  /// No description provided for @registerButton.
  ///
  /// In zh, this message translates to:
  /// **'注册'**
  String get registerButton;

  /// No description provided for @noAccount.
  ///
  /// In zh, this message translates to:
  /// **'还没有账号？'**
  String get noAccount;

  /// No description provided for @hasAccount.
  ///
  /// In zh, this message translates to:
  /// **'已有账号？'**
  String get hasAccount;

  /// No description provided for @goToRegister.
  ///
  /// In zh, this message translates to:
  /// **'去注册'**
  String get goToRegister;

  /// No description provided for @goToLogin.
  ///
  /// In zh, this message translates to:
  /// **'去登录'**
  String get goToLogin;

  /// No description provided for @loginSuccess.
  ///
  /// In zh, this message translates to:
  /// **'登录成功'**
  String get loginSuccess;

  /// No description provided for @loginFailed.
  ///
  /// In zh, this message translates to:
  /// **'登录失败'**
  String get loginFailed;

  /// No description provided for @passwordIncorrect.
  ///
  /// In zh, this message translates to:
  /// **'密码错误'**
  String get passwordIncorrect;

  /// No description provided for @registerSuccess.
  ///
  /// In zh, this message translates to:
  /// **'注册成功'**
  String get registerSuccess;

  /// No description provided for @pleaseEnterUsername.
  ///
  /// In zh, this message translates to:
  /// **'请输入用户名'**
  String get pleaseEnterUsername;

  /// No description provided for @pleaseEnterPassword.
  ///
  /// In zh, this message translates to:
  /// **'请输入密码'**
  String get pleaseEnterPassword;

  /// No description provided for @pleaseEnterEmail.
  ///
  /// In zh, this message translates to:
  /// **'请输入邮箱'**
  String get pleaseEnterEmail;

  /// No description provided for @passwordsNotMatch.
  ///
  /// In zh, this message translates to:
  /// **'两次密码不一致'**
  String get passwordsNotMatch;

  /// No description provided for @profile.
  ///
  /// In zh, this message translates to:
  /// **'个人资料'**
  String get profile;

  /// No description provided for @nickname.
  ///
  /// In zh, this message translates to:
  /// **'昵称'**
  String get nickname;

  /// No description provided for @pleaseEnterNickname.
  ///
  /// In zh, this message translates to:
  /// **'请输入昵称'**
  String get pleaseEnterNickname;

  /// No description provided for @height.
  ///
  /// In zh, this message translates to:
  /// **'身高 (cm)'**
  String get height;

  /// No description provided for @weight.
  ///
  /// In zh, this message translates to:
  /// **'体重 (kg)'**
  String get weight;

  /// No description provided for @allergies.
  ///
  /// In zh, this message translates to:
  /// **'过敏源'**
  String get allergies;

  /// No description provided for @allergiesHint.
  ///
  /// In zh, this message translates to:
  /// **'多个过敏源用逗号分隔'**
  String get allergiesHint;

  /// No description provided for @healthConditions.
  ///
  /// In zh, this message translates to:
  /// **'健康状况'**
  String get healthConditions;

  /// No description provided for @healthConditionsHint.
  ///
  /// In zh, this message translates to:
  /// **'多个健康状况用逗号分隔'**
  String get healthConditionsHint;

  /// No description provided for @preferences.
  ///
  /// In zh, this message translates to:
  /// **'饮食偏好'**
  String get preferences;

  /// No description provided for @preferencesHint.
  ///
  /// In zh, this message translates to:
  /// **'多个偏好用逗号分隔'**
  String get preferencesHint;

  /// No description provided for @save.
  ///
  /// In zh, this message translates to:
  /// **'保存'**
  String get save;

  /// No description provided for @saveSuccess.
  ///
  /// In zh, this message translates to:
  /// **'保存成功'**
  String get saveSuccess;

  /// No description provided for @editProfile.
  ///
  /// In zh, this message translates to:
  /// **'编辑资料'**
  String get editProfile;

  /// No description provided for @tokenBalance.
  ///
  /// In zh, this message translates to:
  /// **'Token余额'**
  String get tokenBalance;

  /// No description provided for @signout.
  ///
  /// In zh, this message translates to:
  /// **'退出登录'**
  String get signout;

  /// No description provided for @confirmSignout.
  ///
  /// In zh, this message translates to:
  /// **'确定要退出登录吗？'**
  String get confirmSignout;

  /// No description provided for @cancel.
  ///
  /// In zh, this message translates to:
  /// **'取消'**
  String get cancel;

  /// No description provided for @confirm.
  ///
  /// In zh, this message translates to:
  /// **'确定'**
  String get confirm;

  /// No description provided for @uploadPhoto.
  ///
  /// In zh, this message translates to:
  /// **'上传照片'**
  String get uploadPhoto;

  /// No description provided for @takePhoto.
  ///
  /// In zh, this message translates to:
  /// **'拍照'**
  String get takePhoto;

  /// No description provided for @chooseFromGallery.
  ///
  /// In zh, this message translates to:
  /// **'从相册选择'**
  String get chooseFromGallery;

  /// No description provided for @analyzing.
  ///
  /// In zh, this message translates to:
  /// **'分析中...'**
  String get analyzing;

  /// No description provided for @analyzeMenu.
  ///
  /// In zh, this message translates to:
  /// **'分析菜单'**
  String get analyzeMenu;

  /// No description provided for @analyzeResult.
  ///
  /// In zh, this message translates to:
  /// **'分析结果'**
  String get analyzeResult;

  /// No description provided for @voiceInput.
  ///
  /// In zh, this message translates to:
  /// **'语音输入'**
  String get voiceInput;

  /// No description provided for @planTravel.
  ///
  /// In zh, this message translates to:
  /// **'规划行程'**
  String get planTravel;

  /// No description provided for @travelResult.
  ///
  /// In zh, this message translates to:
  /// **'行程结果'**
  String get travelResult;

  /// No description provided for @listening.
  ///
  /// In zh, this message translates to:
  /// **'正在聆听...'**
  String get listening;

  /// No description provided for @startRecording.
  ///
  /// In zh, this message translates to:
  /// **'开始录音'**
  String get startRecording;

  /// No description provided for @stopRecording.
  ///
  /// In zh, this message translates to:
  /// **'停止录音'**
  String get stopRecording;

  /// No description provided for @processing.
  ///
  /// In zh, this message translates to:
  /// **'处理中...'**
  String get processing;

  /// No description provided for @error.
  ///
  /// In zh, this message translates to:
  /// **'错误'**
  String get error;

  /// No description provided for @retry.
  ///
  /// In zh, this message translates to:
  /// **'重试'**
  String get retry;

  /// No description provided for @networkError.
  ///
  /// In zh, this message translates to:
  /// **'网络错误，请稍后重试'**
  String get networkError;

  /// No description provided for @language.
  ///
  /// In zh, this message translates to:
  /// **'语言'**
  String get language;

  /// No description provided for @languageSettings.
  ///
  /// In zh, this message translates to:
  /// **'语言设置'**
  String get languageSettings;

  /// No description provided for @chinese.
  ///
  /// In zh, this message translates to:
  /// **'简体中文'**
  String get chinese;

  /// No description provided for @english.
  ///
  /// In zh, this message translates to:
  /// **'English'**
  String get english;

  /// No description provided for @switchLanguage.
  ///
  /// In zh, this message translates to:
  /// **'切换语言'**
  String get switchLanguage;

  /// No description provided for @tokenRecords.
  ///
  /// In zh, this message translates to:
  /// **'Token 使用记录'**
  String get tokenRecords;

  /// No description provided for @noRecords.
  ///
  /// In zh, this message translates to:
  /// **'暂无记录'**
  String get noRecords;

  /// No description provided for @tokenBalanceLabel.
  ///
  /// In zh, this message translates to:
  /// **'Token 余额'**
  String get tokenBalanceLabel;

  /// No description provided for @dailySigninReward.
  ///
  /// In zh, this message translates to:
  /// **'每日签到 +50 Tokens'**
  String get dailySigninReward;

  /// No description provided for @consecutiveSignin.
  ///
  /// In zh, this message translates to:
  /// **'已连续签到 {days} 天'**
  String consecutiveSignin(int days);

  /// No description provided for @balance.
  ///
  /// In zh, this message translates to:
  /// **'余额: {balance}'**
  String balance(int balance);

  /// No description provided for @basicInfo.
  ///
  /// In zh, this message translates to:
  /// **'基础信息'**
  String get basicInfo;

  /// No description provided for @nicknameLabel.
  ///
  /// In zh, this message translates to:
  /// **'昵称'**
  String get nicknameLabel;

  /// No description provided for @nicknameHint.
  ///
  /// In zh, this message translates to:
  /// **'给自己起个好听的昵称吧'**
  String get nicknameHint;

  /// No description provided for @allergiesLabel.
  ///
  /// In zh, this message translates to:
  /// **'过敏源'**
  String get allergiesLabel;

  /// No description provided for @allergiesDesc.
  ///
  /// In zh, this message translates to:
  /// **'选择您的过敏源，AI 将在菜单识别时自动提醒'**
  String get allergiesDesc;

  /// No description provided for @preferencesLabel.
  ///
  /// In zh, this message translates to:
  /// **'饮食偏好'**
  String get preferencesLabel;

  /// No description provided for @preferencesDesc.
  ///
  /// In zh, this message translates to:
  /// **'选择您的饮食偏好，获得更精准的推荐'**
  String get preferencesDesc;

  /// No description provided for @saveSettings.
  ///
  /// In zh, this message translates to:
  /// **'保存设置'**
  String get saveSettings;

  /// No description provided for @saving.
  ///
  /// In zh, this message translates to:
  /// **'保存中...'**
  String get saving;

  /// No description provided for @alreadySignedInToday.
  ///
  /// In zh, this message translates to:
  /// **'今天已经签到过了'**
  String get alreadySignedInToday;

  /// No description provided for @scanMenu.
  ///
  /// In zh, this message translates to:
  /// **'拍摄或上传菜单图片'**
  String get scanMenu;

  /// No description provided for @scanMenuDesc.
  ///
  /// In zh, this message translates to:
  /// **'AI 将为您识别菜品、分析营养、检测过敏原'**
  String get scanMenuDesc;

  /// No description provided for @selectHealthPreferences.
  ///
  /// In zh, this message translates to:
  /// **'选择健康偏好（可选）'**
  String get selectHealthPreferences;

  /// No description provided for @captureMenu.
  ///
  /// In zh, this message translates to:
  /// **'拍摄菜单'**
  String get captureMenu;

  /// No description provided for @chooseFromGalleryMenu.
  ///
  /// In zh, this message translates to:
  /// **'从相册选择'**
  String get chooseFromGalleryMenu;

  /// No description provided for @imageSelectionFailed.
  ///
  /// In zh, this message translates to:
  /// **'选择图片失败: {error}'**
  String imageSelectionFailed(String error);

  /// No description provided for @selectMenuImage.
  ///
  /// In zh, this message translates to:
  /// **'请先选择菜单图片'**
  String get selectMenuImage;

  /// No description provided for @analysisFailed.
  ///
  /// In zh, this message translates to:
  /// **'分析失败: {error}'**
  String analysisFailed(String error);

  /// No description provided for @analysisComplete.
  ///
  /// In zh, this message translates to:
  /// **'分析完成！'**
  String get analysisComplete;

  /// No description provided for @startAnalysis.
  ///
  /// In zh, this message translates to:
  /// **'开始分析（10 Tokens）'**
  String get startAnalysis;

  /// No description provided for @allergyWarnings.
  ///
  /// In zh, this message translates to:
  /// **'过敏警告'**
  String get allergyWarnings;

  /// No description provided for @recommendedForYou.
  ///
  /// In zh, this message translates to:
  /// **'为您推荐'**
  String get recommendedForYou;

  /// No description provided for @identifiedDishes.
  ///
  /// In zh, this message translates to:
  /// **'识别到的菜品'**
  String get identifiedDishes;

  /// No description provided for @recommended.
  ///
  /// In zh, this message translates to:
  /// **'推荐'**
  String get recommended;

  /// No description provided for @calories.
  ///
  /// In zh, this message translates to:
  /// **'热量: {cal} kcal/份'**
  String calories(String cal);

  /// No description provided for @unknownDish.
  ///
  /// In zh, this message translates to:
  /// **'未知菜品'**
  String get unknownDish;

  /// No description provided for @describeTravelNeeds.
  ///
  /// In zh, this message translates to:
  /// **'描述您的旅游需求'**
  String get describeTravelNeeds;

  /// No description provided for @describeTravelNeedsDesc.
  ///
  /// In zh, this message translates to:
  /// **'AI 将为您规划详细行程、查询天气、推荐景点'**
  String get describeTravelNeedsDesc;

  /// No description provided for @yourNeeds.
  ///
  /// In zh, this message translates to:
  /// **'您的需求'**
  String get yourNeeds;

  /// No description provided for @needsPlaceholder.
  ///
  /// In zh, this message translates to:
  /// **'例如：帮我规划周末去苏州的亲子游，不要太累...'**
  String get needsPlaceholder;

  /// No description provided for @generateItinerary.
  ///
  /// In zh, this message translates to:
  /// **'生成行程（50 Tokens）'**
  String get generateItinerary;

  /// No description provided for @generating.
  ///
  /// In zh, this message translates to:
  /// **'正在生成中...'**
  String get generating;

  /// No description provided for @planningFailed.
  ///
  /// In zh, this message translates to:
  /// **'规划失败: {error}'**
  String planningFailed(String error);

  /// No description provided for @planningComplete.
  ///
  /// In zh, this message translates to:
  /// **'行程规划完成！'**
  String get planningComplete;

  /// No description provided for @enterTravelNeeds.
  ///
  /// In zh, this message translates to:
  /// **'请输入您的旅游需求'**
  String get enterTravelNeeds;

  /// No description provided for @trySaying.
  ///
  /// In zh, this message translates to:
  /// **'试试这样说'**
  String get trySaying;

  /// No description provided for @itinerarySchedule.
  ///
  /// In zh, this message translates to:
  /// **'行程安排'**
  String get itinerarySchedule;

  /// No description provided for @travelTips.
  ///
  /// In zh, this message translates to:
  /// **'旅游小贴士'**
  String get travelTips;

  /// No description provided for @aiPoweredLife.
  ///
  /// In zh, this message translates to:
  /// **'AI 驱动的智能生活'**
  String get aiPoweredLife;

  /// No description provided for @tokenTypeDailySignin.
  ///
  /// In zh, this message translates to:
  /// **'每日签到'**
  String get tokenTypeDailySignin;

  /// No description provided for @tokenTypeMenuRecognition.
  ///
  /// In zh, this message translates to:
  /// **'菜单识别'**
  String get tokenTypeMenuRecognition;

  /// No description provided for @tokenTypeTravelPlanning.
  ///
  /// In zh, this message translates to:
  /// **'旅游规划'**
  String get tokenTypeTravelPlanning;

  /// No description provided for @tokenTypeGift.
  ///
  /// In zh, this message translates to:
  /// **'系统赠送'**
  String get tokenTypeGift;

  /// No description provided for @tokenTypeOther.
  ///
  /// In zh, this message translates to:
  /// **'其他'**
  String get tokenTypeOther;

  /// No description provided for @allergySeafood.
  ///
  /// In zh, this message translates to:
  /// **'海鲜'**
  String get allergySeafood;

  /// No description provided for @allergyPeanuts.
  ///
  /// In zh, this message translates to:
  /// **'花生'**
  String get allergyPeanuts;

  /// No description provided for @allergyGluten.
  ///
  /// In zh, this message translates to:
  /// **'麸质'**
  String get allergyGluten;

  /// No description provided for @allergyEggs.
  ///
  /// In zh, this message translates to:
  /// **'蛋类'**
  String get allergyEggs;

  /// No description provided for @allergyDairy.
  ///
  /// In zh, this message translates to:
  /// **'奶制品'**
  String get allergyDairy;

  /// No description provided for @allergyNuts.
  ///
  /// In zh, this message translates to:
  /// **'坚果'**
  String get allergyNuts;

  /// No description provided for @allergySoy.
  ///
  /// In zh, this message translates to:
  /// **'大豆'**
  String get allergySoy;

  /// No description provided for @prefVegetarian.
  ///
  /// In zh, this message translates to:
  /// **'素食'**
  String get prefVegetarian;

  /// No description provided for @prefLowSugar.
  ///
  /// In zh, this message translates to:
  /// **'低糖'**
  String get prefLowSugar;

  /// No description provided for @prefLowFat.
  ///
  /// In zh, this message translates to:
  /// **'低脂'**
  String get prefLowFat;

  /// No description provided for @prefLowSalt.
  ///
  /// In zh, this message translates to:
  /// **'低盐'**
  String get prefLowSalt;

  /// No description provided for @prefHighProtein.
  ///
  /// In zh, this message translates to:
  /// **'高蛋白'**
  String get prefHighProtein;

  /// No description provided for @prefNoSpicy.
  ///
  /// In zh, this message translates to:
  /// **'无辣'**
  String get prefNoSpicy;

  /// No description provided for @healthTagLowOilSalt.
  ///
  /// In zh, this message translates to:
  /// **'少油少盐'**
  String get healthTagLowOilSalt;

  /// No description provided for @healthTagSugarControl.
  ///
  /// In zh, this message translates to:
  /// **'控糖'**
  String get healthTagSugarControl;

  /// No description provided for @healthTagLowFat.
  ///
  /// In zh, this message translates to:
  /// **'低脂'**
  String get healthTagLowFat;

  /// No description provided for @healthTagHighProtein.
  ///
  /// In zh, this message translates to:
  /// **'高蛋白'**
  String get healthTagHighProtein;

  /// No description provided for @healthTagVegetarian.
  ///
  /// In zh, this message translates to:
  /// **'素食'**
  String get healthTagVegetarian;

  /// No description provided for @travelExample1.
  ///
  /// In zh, this message translates to:
  /// **'• 帮我规划一个杭州三日游，喜欢自然风光'**
  String get travelExample1;

  /// No description provided for @travelExample2.
  ///
  /// In zh, this message translates to:
  /// **'• 周末带孩子去上海迪士尼，需要详细攻略'**
  String get travelExample2;

  /// No description provided for @travelExample3.
  ///
  /// In zh, this message translates to:
  /// **'• 下周去成都，想吃美食、看熊猫'**
  String get travelExample3;

  /// No description provided for @changeAvatar.
  ///
  /// In zh, this message translates to:
  /// **'更换头像'**
  String get changeAvatar;

  /// No description provided for @removeAvatar.
  ///
  /// In zh, this message translates to:
  /// **'移除头像'**
  String get removeAvatar;

  /// No description provided for @avatarUpdated.
  ///
  /// In zh, this message translates to:
  /// **'头像已更新'**
  String get avatarUpdated;

  /// No description provided for @avatarRemoved.
  ///
  /// In zh, this message translates to:
  /// **'头像已移除'**
  String get avatarRemoved;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'zh'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'zh':
      return AppLocalizationsZh();
  }

  throw FlutterError(
      'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
      'an issue with the localizations generation tool. Please file an issue '
      'on GitHub with a reproducible sample app and the gen-l10n configuration '
      'that was used.');
}
