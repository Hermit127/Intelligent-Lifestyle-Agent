// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Intelligent Lifestyle Agent';

  @override
  String get intelligentLifestyleAssistant => 'Lifestyle Assistant';

  @override
  String hello(String name) {
    return 'Hello, $name!';
  }

  @override
  String get user => 'User';

  @override
  String get greetingLateNight => 'It\'s late, get some rest';

  @override
  String get greetingMorning => 'Good morning, have a great day';

  @override
  String get greetingNoon => 'Good noon, remember to eat lunch';

  @override
  String get greetingAfternoon => 'Good afternoon, keep going';

  @override
  String get greetingEvening => 'Good evening, relax a bit';

  @override
  String get coreFunctions => 'Core Features';

  @override
  String get quickTools => 'Quick Tools';

  @override
  String get intelligentDining => 'Intelligent Dining';

  @override
  String get intelligentDiningDesc => 'Scan menu, get health advice';

  @override
  String get intelligentTravel => 'Intelligent Travel';

  @override
  String get intelligentTravelDesc => 'Voice planning, easy travel';

  @override
  String tokensPerUse(int tokens) {
    return '$tokens Tokens/use';
  }

  @override
  String get userCenter => 'User Center';

  @override
  String get dailySignin => 'Daily Sign-in';

  @override
  String signinSuccess(int tokens, int streak) {
    return 'Sign-in successful! Gained $tokens Tokens, $streak days streak';
  }

  @override
  String get alreadySignedIn => 'Already signed in today';

  @override
  String get login => 'Login';

  @override
  String get register => 'Register';

  @override
  String get username => 'Username';

  @override
  String get password => 'Password';

  @override
  String get confirmPassword => 'Confirm Password';

  @override
  String get email => 'Email';

  @override
  String get loginButton => 'Login';

  @override
  String get registerButton => 'Register';

  @override
  String get noAccount => 'Don\'t have an account?';

  @override
  String get hasAccount => 'Already have an account?';

  @override
  String get goToRegister => 'Register';

  @override
  String get goToLogin => 'Login';

  @override
  String get loginSuccess => 'Login successful';

  @override
  String get loginFailed => 'Login failed';

  @override
  String get passwordIncorrect => 'Incorrect password';

  @override
  String get registerSuccess => 'Registration successful';

  @override
  String get pleaseEnterUsername => 'Please enter username';

  @override
  String get pleaseEnterPassword => 'Please enter password';

  @override
  String get pleaseEnterEmail => 'Please enter email';

  @override
  String get passwordsNotMatch => 'Passwords do not match';

  @override
  String get profile => 'Profile';

  @override
  String get nickname => 'Nickname';

  @override
  String get pleaseEnterNickname => 'Please enter nickname';

  @override
  String get height => 'Height (cm)';

  @override
  String get weight => 'Weight (kg)';

  @override
  String get allergies => 'Allergies';

  @override
  String get allergiesHint => 'Separate multiple allergies with commas';

  @override
  String get healthConditions => 'Health Conditions';

  @override
  String get healthConditionsHint => 'Separate multiple conditions with commas';

  @override
  String get preferences => 'Dietary Preferences';

  @override
  String get preferencesHint => 'Separate multiple preferences with commas';

  @override
  String get save => 'Save';

  @override
  String get saveSuccess => 'Saved successfully';

  @override
  String get editProfile => 'Edit Profile';

  @override
  String get tokenBalance => 'Token Balance';

  @override
  String get signout => 'Sign Out';

  @override
  String get confirmSignout => 'Are you sure you want to sign out?';

  @override
  String get cancel => 'Cancel';

  @override
  String get confirm => 'Confirm';

  @override
  String get uploadPhoto => 'Upload Photo';

  @override
  String get takePhoto => 'Take Photo';

  @override
  String get chooseFromGallery => 'Choose from Gallery';

  @override
  String get analyzing => 'Analyzing...';

  @override
  String get analyzeMenu => 'Analyze Menu';

  @override
  String get analyzeResult => 'Analysis Result';

  @override
  String get voiceInput => 'Voice Input';

  @override
  String get planTravel => 'Plan Travel';

  @override
  String get travelResult => 'Travel Plan';

  @override
  String get listening => 'Listening...';

  @override
  String get startRecording => 'Start Recording';

  @override
  String get stopRecording => 'Stop Recording';

  @override
  String get processing => 'Processing...';

  @override
  String get error => 'Error';

  @override
  String get retry => 'Retry';

  @override
  String get networkError => 'Network error, please try again later';

  @override
  String get language => 'Language';

  @override
  String get languageSettings => 'Language Settings';

  @override
  String get chinese => '简体中文';

  @override
  String get english => 'English';

  @override
  String get switchLanguage => 'Switch Language';

  @override
  String get tokenRecords => 'Token History';

  @override
  String get noRecords => 'No records';

  @override
  String get tokenBalanceLabel => 'Token Balance';

  @override
  String get dailySigninReward => 'Daily Sign-in +50 Tokens';

  @override
  String consecutiveSignin(int days) {
    return '$days days streak';
  }

  @override
  String balance(int balance) {
    return 'Balance: $balance';
  }

  @override
  String get basicInfo => 'Basic Information';

  @override
  String get nicknameLabel => 'Nickname';

  @override
  String get nicknameHint => 'Give yourself a nice nickname';

  @override
  String get allergiesLabel => 'Allergies';

  @override
  String get allergiesDesc =>
      'Select your allergies, AI will remind you when scanning menu';

  @override
  String get preferencesLabel => 'Dietary Preferences';

  @override
  String get preferencesDesc =>
      'Select your preferences for better recommendations';

  @override
  String get saveSettings => 'Save Settings';

  @override
  String get saving => 'Saving...';

  @override
  String get alreadySignedInToday => 'Already signed in today';

  @override
  String get scanMenu => 'Scan or Upload Menu Image';

  @override
  String get scanMenuDesc =>
      'AI will identify dishes, analyze nutrition, and detect allergens';

  @override
  String get selectHealthPreferences => 'Select Health Preferences (Optional)';

  @override
  String get captureMenu => 'Capture Menu';

  @override
  String get chooseFromGalleryMenu => 'Choose from Gallery';

  @override
  String imageSelectionFailed(String error) {
    return 'Image selection failed: $error';
  }

  @override
  String get selectMenuImage => 'Please select a menu image first';

  @override
  String analysisFailed(String error) {
    return 'Analysis failed: $error';
  }

  @override
  String get analysisComplete => 'Analysis complete!';

  @override
  String get startAnalysis => 'Start Analysis (10 Tokens)';

  @override
  String get allergyWarnings => 'Allergy Warnings';

  @override
  String get recommendedForYou => 'Recommended for You';

  @override
  String get identifiedDishes => 'Identified Dishes';

  @override
  String get recommended => 'Recommended';

  @override
  String calories(String cal) {
    return 'Calories: $cal kcal/serving';
  }

  @override
  String get unknownDish => 'Unknown Dish';

  @override
  String get describeTravelNeeds => 'Describe Your Travel Needs';

  @override
  String get describeTravelNeedsDesc =>
      'AI will plan detailed itinerary, check weather, and recommend attractions';

  @override
  String get yourNeeds => 'Your Needs';

  @override
  String get needsPlaceholder =>
      'e.g., Plan a weekend family trip to Suzhou, not too tiring...';

  @override
  String get generateItinerary => 'Generate Itinerary (50 Tokens)';

  @override
  String get generating => 'Generating...';

  @override
  String planningFailed(String error) {
    return 'Planning failed: $error';
  }

  @override
  String get planningComplete => 'Itinerary planning complete!';

  @override
  String get enterTravelNeeds => 'Please enter your travel needs';

  @override
  String get trySaying => 'Try saying';

  @override
  String get itinerarySchedule => 'Itinerary Schedule';

  @override
  String get travelTips => 'Travel Tips';

  @override
  String get aiPoweredLife => 'AI-Powered Intelligent Life';

  @override
  String get tokenTypeDailySignin => 'Daily Sign-in';

  @override
  String get tokenTypeMenuRecognition => 'Menu Recognition';

  @override
  String get tokenTypeTravelPlanning => 'Travel Planning';

  @override
  String get tokenTypeGift => 'System Gift';

  @override
  String get tokenTypeOther => 'Other';

  @override
  String get allergySeafood => 'Seafood';

  @override
  String get allergyPeanuts => 'Peanuts';

  @override
  String get allergyGluten => 'Gluten';

  @override
  String get allergyEggs => 'Eggs';

  @override
  String get allergyDairy => 'Dairy';

  @override
  String get allergyNuts => 'Nuts';

  @override
  String get allergySoy => 'Soy';

  @override
  String get prefVegetarian => 'Vegetarian';

  @override
  String get prefLowSugar => 'Low Sugar';

  @override
  String get prefLowFat => 'Low Fat';

  @override
  String get prefLowSalt => 'Low Salt';

  @override
  String get prefHighProtein => 'High Protein';

  @override
  String get prefNoSpicy => 'No Spicy';

  @override
  String get healthTagLowOilSalt => 'Low Oil & Salt';

  @override
  String get healthTagSugarControl => 'Sugar Control';

  @override
  String get healthTagLowFat => 'Low Fat';

  @override
  String get healthTagHighProtein => 'High Protein';

  @override
  String get healthTagVegetarian => 'Vegetarian';

  @override
  String get travelExample1 => '• Plan a 3-day trip to Hangzhou, love nature';

  @override
  String get travelExample2 =>
      '• Weekend trip with kids to Shanghai Disneyland, need detailed guide';

  @override
  String get travelExample3 =>
      '• Going to Chengdu next week, want to taste food and see pandas';

  @override
  String get changeAvatar => 'Change Avatar';

  @override
  String get removeAvatar => 'Remove Avatar';

  @override
  String get avatarUpdated => 'Avatar updated';

  @override
  String get avatarRemoved => 'Avatar removed';
}
