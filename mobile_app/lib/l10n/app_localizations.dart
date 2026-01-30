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

  /// No description provided for @calorieCalculator.
  ///
  /// In zh, this message translates to:
  /// **'卡路里计算器'**
  String get calorieCalculator;

  /// No description provided for @healthProfile.
  ///
  /// In zh, this message translates to:
  /// **'健康档案'**
  String get healthProfile;

  /// No description provided for @nearbyRestaurants.
  ///
  /// In zh, this message translates to:
  /// **'附近餐厅'**
  String get nearbyRestaurants;

  /// No description provided for @emergencyServices.
  ///
  /// In zh, this message translates to:
  /// **'紧急服务'**
  String get emergencyServices;

  /// No description provided for @travelHistory.
  ///
  /// In zh, this message translates to:
  /// **'旅游规划历史'**
  String get travelHistory;

  /// No description provided for @travelHistoryDesc.
  ///
  /// In zh, this message translates to:
  /// **'查看以往的旅游规划记录'**
  String get travelHistoryDesc;

  /// No description provided for @healthProfileDesc.
  ///
  /// In zh, this message translates to:
  /// **'管理身体数据和卡路里目标'**
  String get healthProfileDesc;

  /// No description provided for @calorieCalculatorDesc.
  ///
  /// In zh, this message translates to:
  /// **'计算每日卡路里需求'**
  String get calorieCalculatorDesc;

  /// No description provided for @inputMode.
  ///
  /// In zh, this message translates to:
  /// **'输入方式'**
  String get inputMode;

  /// No description provided for @photoRecognition.
  ///
  /// In zh, this message translates to:
  /// **'拍照识别'**
  String get photoRecognition;

  /// No description provided for @manualInput.
  ///
  /// In zh, this message translates to:
  /// **'手动输入'**
  String get manualInput;

  /// No description provided for @inputDishes.
  ///
  /// In zh, this message translates to:
  /// **'输入菜品'**
  String get inputDishes;

  /// No description provided for @dishesHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：\n宫保鸡丁\n清蒸鲈鱼\n西红柿炒蛋\n米饭'**
  String get dishesHint;

  /// No description provided for @preferencesHintShort.
  ///
  /// In zh, this message translates to:
  /// **'例如：少油少盐、控糖、高蛋白、素食'**
  String get preferencesHintShort;

  /// No description provided for @recommendationMode.
  ///
  /// In zh, this message translates to:
  /// **'推荐模式'**
  String get recommendationMode;

  /// No description provided for @explorerMode.
  ///
  /// In zh, this message translates to:
  /// **'尝鲜模式'**
  String get explorerMode;

  /// No description provided for @explorerSubtitle.
  ///
  /// In zh, this message translates to:
  /// **'特色创新'**
  String get explorerSubtitle;

  /// No description provided for @recommendedMode.
  ///
  /// In zh, this message translates to:
  /// **'推荐模式'**
  String get recommendedMode;

  /// No description provided for @recommendedSubtitle.
  ///
  /// In zh, this message translates to:
  /// **'基于偏好'**
  String get recommendedSubtitle;

  /// No description provided for @balancedMode.
  ///
  /// In zh, this message translates to:
  /// **'平衡模式'**
  String get balancedMode;

  /// No description provided for @balancedSubtitle.
  ///
  /// In zh, this message translates to:
  /// **'推荐'**
  String get balancedSubtitle;

  /// No description provided for @todayStatus.
  ///
  /// In zh, this message translates to:
  /// **'今天的状态（选填）'**
  String get todayStatus;

  /// No description provided for @statusHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：训练日、熬夜、工作繁忙'**
  String get statusHint;

  /// No description provided for @budgetAndCalories.
  ///
  /// In zh, this message translates to:
  /// **'预算和热量管理（选填）'**
  String get budgetAndCalories;

  /// No description provided for @mealBudget.
  ///
  /// In zh, this message translates to:
  /// **'本餐预算（元）'**
  String get mealBudget;

  /// No description provided for @targetCalories.
  ///
  /// In zh, this message translates to:
  /// **'目标卡路里'**
  String get targetCalories;

  /// No description provided for @selectedDishes.
  ///
  /// In zh, this message translates to:
  /// **'已选择菜品'**
  String get selectedDishes;

  /// No description provided for @totalCalories.
  ///
  /// In zh, this message translates to:
  /// **'总卡路里'**
  String get totalCalories;

  /// No description provided for @addToTodayCalories.
  ///
  /// In zh, this message translates to:
  /// **'添加到今日卡路里'**
  String get addToTodayCalories;

  /// No description provided for @adding.
  ///
  /// In zh, this message translates to:
  /// **'添加中...'**
  String get adding;

  /// No description provided for @addCaloriesSuccess.
  ///
  /// In zh, this message translates to:
  /// **'✅ 已添加 {cal} 卡路里到今日记录'**
  String addCaloriesSuccess(String cal);

  /// No description provided for @addCaloriesFailed.
  ///
  /// In zh, this message translates to:
  /// **'添加失败: {error}'**
  String addCaloriesFailed(String error);

  /// No description provided for @pleaseEnterDishName.
  ///
  /// In zh, this message translates to:
  /// **'请输入菜品名称'**
  String get pleaseEnterDishName;

  /// No description provided for @refresh.
  ///
  /// In zh, this message translates to:
  /// **'刷新'**
  String get refresh;

  /// No description provided for @close.
  ///
  /// In zh, this message translates to:
  /// **'关闭'**
  String get close;

  /// No description provided for @weather.
  ///
  /// In zh, this message translates to:
  /// **'天气'**
  String get weather;

  /// No description provided for @target.
  ///
  /// In zh, this message translates to:
  /// **'目标'**
  String get target;

  /// No description provided for @consumed.
  ///
  /// In zh, this message translates to:
  /// **'已摄入'**
  String get consumed;

  /// No description provided for @remaining.
  ///
  /// In zh, this message translates to:
  /// **'剩余'**
  String get remaining;

  /// No description provided for @overTarget.
  ///
  /// In zh, this message translates to:
  /// **'超出'**
  String get overTarget;

  /// No description provided for @learningModeOn.
  ///
  /// In zh, this message translates to:
  /// **'学习模式已开启'**
  String get learningModeOn;

  /// No description provided for @normalMode.
  ///
  /// In zh, this message translates to:
  /// **'普通模式'**
  String get normalMode;

  /// No description provided for @viewAnalysisProcess.
  ///
  /// In zh, this message translates to:
  /// **'查看分析思考过程'**
  String get viewAnalysisProcess;

  /// No description provided for @gotIt.
  ///
  /// In zh, this message translates to:
  /// **'知道了'**
  String get gotIt;

  /// No description provided for @todayCalories.
  ///
  /// In zh, this message translates to:
  /// **'今日卡路里'**
  String get todayCalories;

  /// No description provided for @recommendationReason.
  ///
  /// In zh, this message translates to:
  /// **'推荐说明'**
  String get recommendationReason;

  /// No description provided for @budgetAnalysis.
  ///
  /// In zh, this message translates to:
  /// **'预算分析'**
  String get budgetAnalysis;

  /// No description provided for @budget.
  ///
  /// In zh, this message translates to:
  /// **'预算'**
  String get budget;

  /// No description provided for @estimatedCost.
  ///
  /// In zh, this message translates to:
  /// **'预计花费'**
  String get estimatedCost;

  /// No description provided for @remainingOrOver.
  ///
  /// In zh, this message translates to:
  /// **'剩余/超出'**
  String get remainingOrOver;

  /// No description provided for @calorieAnalysis.
  ///
  /// In zh, this message translates to:
  /// **'卡路里分析'**
  String get calorieAnalysis;

  /// No description provided for @dishCalorieDetail.
  ///
  /// In zh, this message translates to:
  /// **'菜品卡路里明细'**
  String get dishCalorieDetail;

  /// No description provided for @calorieCalculatorTitle.
  ///
  /// In zh, this message translates to:
  /// **'计算您的每日卡路里需求'**
  String get calorieCalculatorTitle;

  /// No description provided for @bmrFormula.
  ///
  /// In zh, this message translates to:
  /// **'基于科学的Mifflin-St Jeor公式'**
  String get bmrFormula;

  /// No description provided for @heightCm.
  ///
  /// In zh, this message translates to:
  /// **'身高（厘米）'**
  String get heightCm;

  /// No description provided for @heightHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：175'**
  String get heightHint;

  /// No description provided for @pleaseEnterHeight.
  ///
  /// In zh, this message translates to:
  /// **'请输入身高'**
  String get pleaseEnterHeight;

  /// No description provided for @invalidHeight.
  ///
  /// In zh, this message translates to:
  /// **'请输入有效的身高（50-300厘米）'**
  String get invalidHeight;

  /// No description provided for @weightKg.
  ///
  /// In zh, this message translates to:
  /// **'体重（公斤）'**
  String get weightKg;

  /// No description provided for @weightHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：70'**
  String get weightHint;

  /// No description provided for @pleaseEnterWeight.
  ///
  /// In zh, this message translates to:
  /// **'请输入体重'**
  String get pleaseEnterWeight;

  /// No description provided for @invalidWeight.
  ///
  /// In zh, this message translates to:
  /// **'请输入有效的体重（20-500公斤）'**
  String get invalidWeight;

  /// No description provided for @age.
  ///
  /// In zh, this message translates to:
  /// **'年龄'**
  String get age;

  /// No description provided for @ageHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：30'**
  String get ageHint;

  /// No description provided for @pleaseEnterAge.
  ///
  /// In zh, this message translates to:
  /// **'请输入年龄'**
  String get pleaseEnterAge;

  /// No description provided for @invalidAge.
  ///
  /// In zh, this message translates to:
  /// **'请输入有效的年龄（1-150岁）'**
  String get invalidAge;

  /// No description provided for @gender.
  ///
  /// In zh, this message translates to:
  /// **'性别'**
  String get gender;

  /// No description provided for @male.
  ///
  /// In zh, this message translates to:
  /// **'男'**
  String get male;

  /// No description provided for @female.
  ///
  /// In zh, this message translates to:
  /// **'女'**
  String get female;

  /// No description provided for @activityLevel.
  ///
  /// In zh, this message translates to:
  /// **'活动水平'**
  String get activityLevel;

  /// No description provided for @activitySedentary.
  ///
  /// In zh, this message translates to:
  /// **'久坐（很少运动）'**
  String get activitySedentary;

  /// No description provided for @activityLight.
  ///
  /// In zh, this message translates to:
  /// **'轻度活动（每周1-3天）'**
  String get activityLight;

  /// No description provided for @activityModerate.
  ///
  /// In zh, this message translates to:
  /// **'中度活动（每周3-5天）'**
  String get activityModerate;

  /// No description provided for @activityActive.
  ///
  /// In zh, this message translates to:
  /// **'高度活动（每周6-7天）'**
  String get activityActive;

  /// No description provided for @activityVeryActive.
  ///
  /// In zh, this message translates to:
  /// **'非常活跃（每天运动）'**
  String get activityVeryActive;

  /// No description provided for @calculating.
  ///
  /// In zh, this message translates to:
  /// **'计算中...'**
  String get calculating;

  /// No description provided for @calculateCalories.
  ///
  /// In zh, this message translates to:
  /// **'计算卡路里'**
  String get calculateCalories;

  /// No description provided for @dailyEnergyExpenditure.
  ///
  /// In zh, this message translates to:
  /// **'每日能量消耗'**
  String get dailyEnergyExpenditure;

  /// No description provided for @bmiTitle.
  ///
  /// In zh, this message translates to:
  /// **'BMI 身体质量指数'**
  String get bmiTitle;

  /// No description provided for @bmr.
  ///
  /// In zh, this message translates to:
  /// **'基础代谢率 (BMR)'**
  String get bmr;

  /// No description provided for @bmrDesc.
  ///
  /// In zh, this message translates to:
  /// **'静息状态下的能量消耗'**
  String get bmrDesc;

  /// No description provided for @tdee.
  ///
  /// In zh, this message translates to:
  /// **'总日消耗 (TDEE)'**
  String get tdee;

  /// No description provided for @recommendedDailyIntake.
  ///
  /// In zh, this message translates to:
  /// **'推荐每日摄入'**
  String get recommendedDailyIntake;

  /// No description provided for @weightLossGoal.
  ///
  /// In zh, this message translates to:
  /// **'减重目标'**
  String get weightLossGoal;

  /// No description provided for @maintainWeight.
  ///
  /// In zh, this message translates to:
  /// **'维持体重'**
  String get maintainWeight;

  /// No description provided for @weightGainGoal.
  ///
  /// In zh, this message translates to:
  /// **'增重目标'**
  String get weightGainGoal;

  /// No description provided for @saveToHealthProfile.
  ///
  /// In zh, this message translates to:
  /// **'保存到健康档案'**
  String get saveToHealthProfile;

  /// No description provided for @calculationFailed.
  ///
  /// In zh, this message translates to:
  /// **'计算失败: {error}'**
  String calculationFailed(String error);

  /// No description provided for @savedToProfile.
  ///
  /// In zh, this message translates to:
  /// **'已保存到健康档案'**
  String get savedToProfile;

  /// No description provided for @saveFailed.
  ///
  /// In zh, this message translates to:
  /// **'保存失败: {error}'**
  String saveFailed(String error);

  /// No description provided for @underweight.
  ///
  /// In zh, this message translates to:
  /// **'偏瘦'**
  String get underweight;

  /// No description provided for @normal.
  ///
  /// In zh, this message translates to:
  /// **'正常'**
  String get normal;

  /// No description provided for @overweight.
  ///
  /// In zh, this message translates to:
  /// **'偏胖'**
  String get overweight;

  /// No description provided for @obese.
  ///
  /// In zh, this message translates to:
  /// **'肥胖'**
  String get obese;

  /// No description provided for @voiceAssistant.
  ///
  /// In zh, this message translates to:
  /// **'语音助手'**
  String get voiceAssistant;

  /// No description provided for @emergencyServicesTitle.
  ///
  /// In zh, this message translates to:
  /// **'紧急服务'**
  String get emergencyServicesTitle;

  /// No description provided for @emergencyRecommendation.
  ///
  /// In zh, this message translates to:
  /// **'紧急服务推荐'**
  String get emergencyRecommendation;

  /// No description provided for @emergencyDesc.
  ///
  /// In zh, this message translates to:
  /// **'描述您的紧急情况，我会快速为您找到附近的服务点'**
  String get emergencyDesc;

  /// No description provided for @restaurantRecommendation.
  ///
  /// In zh, this message translates to:
  /// **'餐厅推荐'**
  String get restaurantRecommendation;

  /// No description provided for @routePlanning.
  ///
  /// In zh, this message translates to:
  /// **'路线规划'**
  String get routePlanning;

  /// No description provided for @hotelRecommendation.
  ///
  /// In zh, this message translates to:
  /// **'酒店推荐'**
  String get hotelRecommendation;

  /// No description provided for @sick.
  ///
  /// In zh, this message translates to:
  /// **'生病'**
  String get sick;

  /// No description provided for @trainingDay.
  ///
  /// In zh, this message translates to:
  /// **'训练日'**
  String get trainingDay;

  /// No description provided for @dinnerParty.
  ///
  /// In zh, this message translates to:
  /// **'聚餐'**
  String get dinnerParty;

  /// No description provided for @stayUpLate.
  ///
  /// In zh, this message translates to:
  /// **'熬夜'**
  String get stayUpLate;

  /// No description provided for @exam.
  ///
  /// In zh, this message translates to:
  /// **'考试'**
  String get exam;

  /// No description provided for @busyWork.
  ///
  /// In zh, this message translates to:
  /// **'工作繁忙'**
  String get busyWork;

  /// No description provided for @keyFactors.
  ///
  /// In zh, this message translates to:
  /// **'关键考虑因素'**
  String get keyFactors;

  /// No description provided for @healthTips.
  ///
  /// In zh, this message translates to:
  /// **'健康建议'**
  String get healthTips;

  /// No description provided for @estimatedIntake.
  ///
  /// In zh, this message translates to:
  /// **'预计摄入'**
  String get estimatedIntake;

  /// No description provided for @estimatedSpend.
  ///
  /// In zh, this message translates to:
  /// **'预计花费'**
  String get estimatedSpend;

  /// No description provided for @analysisInsights.
  ///
  /// In zh, this message translates to:
  /// **'分析洞察'**
  String get analysisInsights;

  /// No description provided for @temperature.
  ///
  /// In zh, this message translates to:
  /// **'温度'**
  String get temperature;

  /// No description provided for @humidity.
  ///
  /// In zh, this message translates to:
  /// **'湿度'**
  String get humidity;

  /// No description provided for @windDirection.
  ///
  /// In zh, this message translates to:
  /// **'风向'**
  String get windDirection;

  /// No description provided for @windPower.
  ///
  /// In zh, this message translates to:
  /// **'风力'**
  String get windPower;

  /// No description provided for @updateTime.
  ///
  /// In zh, this message translates to:
  /// **'更新时间'**
  String get updateTime;

  /// No description provided for @unknown.
  ///
  /// In zh, this message translates to:
  /// **'未知'**
  String get unknown;

  /// No description provided for @needMicPermission.
  ///
  /// In zh, this message translates to:
  /// **'需要麦克风权限'**
  String get needMicPermission;

  /// No description provided for @recording.
  ///
  /// In zh, this message translates to:
  /// **'正在录音…'**
  String get recording;

  /// No description provided for @recordFailed.
  ///
  /// In zh, this message translates to:
  /// **'录音失败: {error}'**
  String recordFailed(String error);

  /// No description provided for @recognizing.
  ///
  /// In zh, this message translates to:
  /// **'识别中…'**
  String get recognizing;

  /// No description provided for @noSpeechRecognized.
  ///
  /// In zh, this message translates to:
  /// **'未识别到语音（请确保录音清晰、时长≥2秒，或直接输入文字）'**
  String get noSpeechRecognized;

  /// No description provided for @sttUnavailable.
  ///
  /// In zh, this message translates to:
  /// **'语音识别暂不可用（请检查网络或直接输入文字）'**
  String get sttUnavailable;

  /// No description provided for @stopRecordFailed.
  ///
  /// In zh, this message translates to:
  /// **'结束录音失败: {error}'**
  String stopRecordFailed(String error);

  /// No description provided for @responseFormatError.
  ///
  /// In zh, this message translates to:
  /// **'响应格式异常，请重试'**
  String get responseFormatError;

  /// No description provided for @noActionRecognized.
  ///
  /// In zh, this message translates to:
  /// **'未识别到操作'**
  String get noActionRecognized;

  /// No description provided for @requestFailed.
  ///
  /// In zh, this message translates to:
  /// **'请求失败: {error}'**
  String requestFailed(String error);

  /// No description provided for @voiceInputHint.
  ///
  /// In zh, this message translates to:
  /// **'说出或输入指令，如：打开餐饮、签到、规划北京5日游'**
  String get voiceInputHint;

  /// No description provided for @stopAndRecognize.
  ///
  /// In zh, this message translates to:
  /// **'停止并识别'**
  String get stopAndRecognize;

  /// No description provided for @record.
  ///
  /// In zh, this message translates to:
  /// **'录音'**
  String get record;

  /// No description provided for @send.
  ///
  /// In zh, this message translates to:
  /// **'发送'**
  String get send;

  /// No description provided for @explorerModeSelected.
  ///
  /// In zh, this message translates to:
  /// **'已选择尝鲜模式：将推荐特色创新菜品'**
  String get explorerModeSelected;

  /// No description provided for @recommendedModeSelected.
  ///
  /// In zh, this message translates to:
  /// **'已选择推荐模式：将严格根据您的偏好推荐'**
  String get recommendedModeSelected;

  /// No description provided for @balancedModeSelected.
  ///
  /// In zh, this message translates to:
  /// **'已选择平衡模式：综合考虑口味和营养'**
  String get balancedModeSelected;

  /// No description provided for @overTargetPercent.
  ///
  /// In zh, this message translates to:
  /// **'已超出目标 {p}%'**
  String overTargetPercent(Object p);

  /// No description provided for @completedPercent.
  ///
  /// In zh, this message translates to:
  /// **'已完成 {p}%'**
  String completedPercent(Object p);

  /// No description provided for @reachedTargetPercent.
  ///
  /// In zh, this message translates to:
  /// **'已达目标的 {p}%'**
  String reachedTargetPercent(Object p);

  /// No description provided for @loadFailed.
  ///
  /// In zh, this message translates to:
  /// **'加载失败: {error}'**
  String loadFailed(String error);

  /// No description provided for @bmrPerDay.
  ///
  /// In zh, this message translates to:
  /// **'基础代谢: {bmr} kcal/天'**
  String bmrPerDay(Object bmr);

  /// No description provided for @tdeePerDay.
  ///
  /// In zh, this message translates to:
  /// **'总日消耗: {tdee} kcal/天'**
  String tdeePerDay(Object tdee);

  /// No description provided for @birthDate.
  ///
  /// In zh, this message translates to:
  /// **'出生日期'**
  String get birthDate;

  /// No description provided for @pleaseSelect.
  ///
  /// In zh, this message translates to:
  /// **'请选择'**
  String get pleaseSelect;

  /// No description provided for @activityIntensity.
  ///
  /// In zh, this message translates to:
  /// **'日常活动强度'**
  String get activityIntensity;

  /// No description provided for @targetSettingsOptional.
  ///
  /// In zh, this message translates to:
  /// **'目标设置（选填）'**
  String get targetSettingsOptional;

  /// No description provided for @targetDailyCalories.
  ///
  /// In zh, this message translates to:
  /// **'目标每日卡路里'**
  String get targetDailyCalories;

  /// No description provided for @targetCaloriesHelper.
  ///
  /// In zh, this message translates to:
  /// **'如不填写，系统将根据您的活动水平自动计算'**
  String get targetCaloriesHelper;

  /// No description provided for @invalidCalories.
  ///
  /// In zh, this message translates to:
  /// **'请输入有效的卡路里（800-5000）'**
  String get invalidCalories;

  /// No description provided for @saveHealthProfile.
  ///
  /// In zh, this message translates to:
  /// **'保存健康档案'**
  String get saveHealthProfile;

  /// No description provided for @healthBasicInfo.
  ///
  /// In zh, this message translates to:
  /// **'基本信息'**
  String get healthBasicInfo;

  /// No description provided for @describeEmergencySituation.
  ///
  /// In zh, this message translates to:
  /// **'请描述您的紧急情况'**
  String get describeEmergencySituation;

  /// No description provided for @cannotGetLocation.
  ///
  /// In zh, this message translates to:
  /// **'无法获取位置信息'**
  String get cannotGetLocation;

  /// No description provided for @describeYourSituation.
  ///
  /// In zh, this message translates to:
  /// **'描述您的情况'**
  String get describeYourSituation;

  /// No description provided for @emergencySituationHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：我生病了，需要找医院\n或者：手机没电了，想买充电宝'**
  String get emergencySituationHint;

  /// No description provided for @searching.
  ///
  /// In zh, this message translates to:
  /// **'搜索中...'**
  String get searching;

  /// No description provided for @findServices.
  ///
  /// In zh, this message translates to:
  /// **'查找服务'**
  String get findServices;

  /// No description provided for @currentLocation.
  ///
  /// In zh, this message translates to:
  /// **'当前位置'**
  String get currentLocation;

  /// No description provided for @recommendFailed.
  ///
  /// In zh, this message translates to:
  /// **'推荐失败: {error}'**
  String recommendFailed(String error);

  /// No description provided for @imSick.
  ///
  /// In zh, this message translates to:
  /// **'我生病了'**
  String get imSick;

  /// No description provided for @phoneLowBattery.
  ///
  /// In zh, this message translates to:
  /// **'手机没电'**
  String get phoneLowBattery;

  /// No description provided for @carNoGas.
  ///
  /// In zh, this message translates to:
  /// **'车没油了'**
  String get carNoGas;

  /// No description provided for @buyMedicine.
  ///
  /// In zh, this message translates to:
  /// **'买药'**
  String get buyMedicine;

  /// No description provided for @enterDietaryNeeds.
  ///
  /// In zh, this message translates to:
  /// **'请输入您的饮食需求'**
  String get enterDietaryNeeds;

  /// No description provided for @smartRestaurantRecommend.
  ///
  /// In zh, this message translates to:
  /// **'智能餐厅推荐'**
  String get smartRestaurantRecommend;

  /// No description provided for @restaurantRecommendDesc.
  ///
  /// In zh, this message translates to:
  /// **'告诉我您想吃什么，我会为您推荐附近合适的餐厅'**
  String get restaurantRecommendDesc;

  /// No description provided for @yourDietaryNeeds.
  ///
  /// In zh, this message translates to:
  /// **'您的饮食需求'**
  String get yourDietaryNeeds;

  /// No description provided for @restaurantHint.
  ///
  /// In zh, this message translates to:
  /// **'例如：想吃火锅，预算100左右\n或者：清淡的餐厅，适合多人聚餐'**
  String get restaurantHint;

  /// No description provided for @findRestaurants.
  ///
  /// In zh, this message translates to:
  /// **'查找餐厅'**
  String get findRestaurants;

  /// No description provided for @recommending.
  ///
  /// In zh, this message translates to:
  /// **'推荐中...'**
  String get recommending;

  /// No description provided for @travelPlanning.
  ///
  /// In zh, this message translates to:
  /// **'旅游规划'**
  String get travelPlanning;

  /// No description provided for @selectScheme.
  ///
  /// In zh, this message translates to:
  /// **'选择生成方案'**
  String get selectScheme;

  /// No description provided for @smartRecommend.
  ///
  /// In zh, this message translates to:
  /// **'智能推荐'**
  String get smartRecommend;

  /// No description provided for @smartRecommendSubtitle.
  ///
  /// In zh, this message translates to:
  /// **'根据天气自动选择'**
  String get smartRecommendSubtitle;

  /// No description provided for @sunnyOnly50.
  ///
  /// In zh, this message translates to:
  /// **'仅晴天方案（50 Tokens）'**
  String get sunnyOnly50;

  /// No description provided for @sunnySubtitle.
  ///
  /// In zh, this message translates to:
  /// **'适合户外活动'**
  String get sunnySubtitle;

  /// No description provided for @rainyOnly50.
  ///
  /// In zh, this message translates to:
  /// **'仅雨天方案（50 Tokens）'**
  String get rainyOnly50;

  /// No description provided for @rainySubtitle.
  ///
  /// In zh, this message translates to:
  /// **'室内活动为主'**
  String get rainySubtitle;

  /// No description provided for @dualScheme100.
  ///
  /// In zh, this message translates to:
  /// **'双方案（100 Tokens）'**
  String get dualScheme100;

  /// No description provided for @dualSubtitle.
  ///
  /// In zh, this message translates to:
  /// **'同时生成晴天和雨天方案'**
  String get dualSubtitle;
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
