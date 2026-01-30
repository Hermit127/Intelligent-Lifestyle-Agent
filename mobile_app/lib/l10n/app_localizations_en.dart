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

  @override
  String get calorieCalculator => 'Calorie Calculator';

  @override
  String get healthProfile => 'Health Profile';

  @override
  String get nearbyRestaurants => 'Nearby Restaurants';

  @override
  String get emergencyServices => 'Emergency Services';

  @override
  String get travelHistory => 'Travel History';

  @override
  String get travelHistoryDesc => 'View past travel plans';

  @override
  String get healthProfileDesc => 'Manage body data and calorie goals';

  @override
  String get calorieCalculatorDesc => 'Calculate daily calorie needs';

  @override
  String get inputMode => 'Input Mode';

  @override
  String get photoRecognition => 'Photo Recognition';

  @override
  String get manualInput => 'Manual Input';

  @override
  String get inputDishes => 'Input Dishes';

  @override
  String get dishesHint =>
      'e.g.:\nKung Pao Chicken\nSteamed Sea Bass\nScrambled Eggs with Tomato\nRice';

  @override
  String get preferencesHintShort =>
      'e.g.: Low oil & salt, Sugar control, High protein, Vegetarian';

  @override
  String get recommendationMode => 'Recommendation Mode';

  @override
  String get explorerMode => 'Explorer Mode';

  @override
  String get explorerSubtitle => 'Try something new';

  @override
  String get recommendedMode => 'Recommended Mode';

  @override
  String get recommendedSubtitle => 'Based on preferences';

  @override
  String get balancedMode => 'Balanced Mode';

  @override
  String get balancedSubtitle => 'Recommended';

  @override
  String get todayStatus => 'Today\'s Status (Optional)';

  @override
  String get statusHint => 'e.g.: Training day, Stay up late, Busy work';

  @override
  String get budgetAndCalories => 'Budget & Calorie Management (Optional)';

  @override
  String get mealBudget => 'Meal Budget (¥)';

  @override
  String get targetCalories => 'Target Calories';

  @override
  String get selectedDishes => 'Selected Dishes';

  @override
  String get totalCalories => 'Total Calories';

  @override
  String get addToTodayCalories => 'Add to Today\'s Calories';

  @override
  String get adding => 'Adding...';

  @override
  String addCaloriesSuccess(String cal) {
    return '✅ Added $cal calories to today\'s record';
  }

  @override
  String addCaloriesFailed(String error) {
    return 'Add failed: $error';
  }

  @override
  String get pleaseEnterDishName => 'Please enter dish name';

  @override
  String get refresh => 'Refresh';

  @override
  String get close => 'Close';

  @override
  String get weather => 'Weather';

  @override
  String get target => 'Target';

  @override
  String get consumed => 'Consumed';

  @override
  String get remaining => 'Remaining';

  @override
  String get overTarget => 'Over';

  @override
  String get learningModeOn => 'Learning mode enabled';

  @override
  String get normalMode => 'Normal mode';

  @override
  String get viewAnalysisProcess => 'View Analysis Process';

  @override
  String get gotIt => 'Got it';

  @override
  String get todayCalories => 'Today\'s Calories';

  @override
  String get recommendationReason => 'Recommendation Reason';

  @override
  String get budgetAnalysis => 'Budget Analysis';

  @override
  String get budget => 'Budget';

  @override
  String get estimatedCost => 'Estimated Cost';

  @override
  String get remainingOrOver => 'Remaining/Over';

  @override
  String get calorieAnalysis => 'Calorie Analysis';

  @override
  String get dishCalorieDetail => 'Dish Calorie Details';

  @override
  String get calorieCalculatorTitle => 'Calculate Your Daily Calorie Needs';

  @override
  String get bmrFormula => 'Based on Mifflin-St Jeor Formula';

  @override
  String get heightCm => 'Height (cm)';

  @override
  String get heightHint => 'e.g.: 175';

  @override
  String get pleaseEnterHeight => 'Please enter height';

  @override
  String get invalidHeight => 'Please enter valid height (50-300 cm)';

  @override
  String get weightKg => 'Weight (kg)';

  @override
  String get weightHint => 'e.g.: 70';

  @override
  String get pleaseEnterWeight => 'Please enter weight';

  @override
  String get invalidWeight => 'Please enter valid weight (20-500 kg)';

  @override
  String get age => 'Age';

  @override
  String get ageHint => 'e.g.: 30';

  @override
  String get pleaseEnterAge => 'Please enter age';

  @override
  String get invalidAge => 'Please enter valid age (1-150)';

  @override
  String get gender => 'Gender';

  @override
  String get male => 'Male';

  @override
  String get female => 'Female';

  @override
  String get activityLevel => 'Activity Level';

  @override
  String get activitySedentary => 'Sedentary (little exercise)';

  @override
  String get activityLight => 'Light (1-3 days/week)';

  @override
  String get activityModerate => 'Moderate (3-5 days/week)';

  @override
  String get activityActive => 'Active (6-7 days/week)';

  @override
  String get activityVeryActive => 'Very active (daily exercise)';

  @override
  String get calculating => 'Calculating...';

  @override
  String get calculateCalories => 'Calculate Calories';

  @override
  String get dailyEnergyExpenditure => 'Daily Energy Expenditure';

  @override
  String get bmiTitle => 'BMI - Body Mass Index';

  @override
  String get bmr => 'Basal Metabolic Rate (BMR)';

  @override
  String get bmrDesc => 'Energy expenditure at rest';

  @override
  String get tdee => 'Total Daily Expenditure (TDEE)';

  @override
  String get recommendedDailyIntake => 'Recommended Daily Intake';

  @override
  String get weightLossGoal => 'Weight Loss Goal';

  @override
  String get maintainWeight => 'Maintain Weight';

  @override
  String get weightGainGoal => 'Weight Gain Goal';

  @override
  String get saveToHealthProfile => 'Save to Health Profile';

  @override
  String calculationFailed(String error) {
    return 'Calculation failed: $error';
  }

  @override
  String get savedToProfile => 'Saved to health profile';

  @override
  String saveFailed(String error) {
    return 'Save failed: $error';
  }

  @override
  String get underweight => 'Underweight';

  @override
  String get normal => 'Normal';

  @override
  String get overweight => 'Overweight';

  @override
  String get obese => 'Obese';

  @override
  String get voiceAssistant => 'Voice Assistant';

  @override
  String get emergencyServicesTitle => 'Emergency Services';

  @override
  String get emergencyRecommendation => 'Emergency Service Recommendation';

  @override
  String get emergencyDesc =>
      'Describe your emergency, I\'ll quickly find nearby services';

  @override
  String get restaurantRecommendation => 'Restaurant Recommendation';

  @override
  String get routePlanning => 'Route Planning';

  @override
  String get hotelRecommendation => 'Hotel Recommendation';

  @override
  String get sick => 'Sick';

  @override
  String get trainingDay => 'Training Day';

  @override
  String get dinnerParty => 'Dinner Party';

  @override
  String get stayUpLate => 'Stay Up Late';

  @override
  String get exam => 'Exam';

  @override
  String get busyWork => 'Busy Work';

  @override
  String get keyFactors => 'Key Factors';

  @override
  String get healthTips => 'Health Tips';

  @override
  String get estimatedIntake => 'Estimated Intake';

  @override
  String get estimatedSpend => 'Estimated Spend';

  @override
  String get analysisInsights => 'Analysis Insights';

  @override
  String get temperature => 'Temperature';

  @override
  String get humidity => 'Humidity';

  @override
  String get windDirection => 'Wind Direction';

  @override
  String get windPower => 'Wind Power';

  @override
  String get updateTime => 'Update Time';

  @override
  String get unknown => 'Unknown';

  @override
  String get needMicPermission => 'Microphone permission required';

  @override
  String get recording => 'Recording…';

  @override
  String recordFailed(String error) {
    return 'Recording failed: $error';
  }

  @override
  String get recognizing => 'Recognizing…';

  @override
  String get noSpeechRecognized =>
      'No speech recognized (ensure clear recording, ≥2 sec, or type)';

  @override
  String get sttUnavailable =>
      'Speech recognition unavailable (check network or type)';

  @override
  String stopRecordFailed(String error) {
    return 'Failed to stop recording: $error';
  }

  @override
  String get responseFormatError => 'Response format error, please retry';

  @override
  String get noActionRecognized => 'No action recognized';

  @override
  String requestFailed(String error) {
    return 'Request failed: $error';
  }

  @override
  String get voiceInputHint =>
      'Say or type: Open dining, Sign in, Plan 5-day Beijing trip';

  @override
  String get stopAndRecognize => 'Stop & Recognize';

  @override
  String get record => 'Record';

  @override
  String get send => 'Send';

  @override
  String get explorerModeSelected =>
      'Explorer mode: will recommend innovative dishes';

  @override
  String get recommendedModeSelected =>
      'Recommended mode: based on your preferences';

  @override
  String get balancedModeSelected =>
      'Balanced mode: taste and nutrition balanced';

  @override
  String overTargetPercent(Object p) {
    return 'Over target by $p%';
  }

  @override
  String completedPercent(Object p) {
    return 'Completed $p%';
  }

  @override
  String reachedTargetPercent(Object p) {
    return 'Reached $p% of target';
  }

  @override
  String loadFailed(String error) {
    return 'Load failed: $error';
  }

  @override
  String bmrPerDay(Object bmr) {
    return 'BMR: $bmr kcal/day';
  }

  @override
  String tdeePerDay(Object tdee) {
    return 'TDEE: $tdee kcal/day';
  }

  @override
  String get birthDate => 'Birth Date';

  @override
  String get pleaseSelect => 'Please select';

  @override
  String get activityIntensity => 'Activity Intensity';

  @override
  String get targetSettingsOptional => 'Target Settings (Optional)';

  @override
  String get targetDailyCalories => 'Target Daily Calories';

  @override
  String get targetCaloriesHelper =>
      'Leave blank for auto-calculation based on activity level';

  @override
  String get invalidCalories => 'Enter valid calories (800-5000)';

  @override
  String get saveHealthProfile => 'Save Health Profile';

  @override
  String get healthBasicInfo => 'Basic Information';

  @override
  String get describeEmergencySituation => 'Please describe your emergency';

  @override
  String get cannotGetLocation => 'Cannot get location';

  @override
  String get describeYourSituation => 'Describe your situation';

  @override
  String get emergencySituationHint =>
      'e.g.: I\'m sick, need to find a hospital\nOr: Phone dying, need a charger';

  @override
  String get searching => 'Searching...';

  @override
  String get findServices => 'Find Services';

  @override
  String get currentLocation => 'Current Location';

  @override
  String recommendFailed(String error) {
    return 'Recommendation failed: $error';
  }

  @override
  String get imSick => 'I\'m Sick';

  @override
  String get phoneLowBattery => 'Phone Low Battery';

  @override
  String get carNoGas => 'Car Out of Gas';

  @override
  String get buyMedicine => 'Buy Medicine';

  @override
  String get enterDietaryNeeds => 'Please enter your dietary needs';

  @override
  String get smartRestaurantRecommend => 'Smart Restaurant Recommendation';

  @override
  String get restaurantRecommendDesc =>
      'Tell me what you want to eat, I\'ll recommend nearby restaurants';

  @override
  String get yourDietaryNeeds => 'Your Dietary Needs';

  @override
  String get restaurantHint =>
      'e.g.: Hot pot, budget ~100\nOr: Light food, group dining';

  @override
  String get findRestaurants => 'Find Restaurants';

  @override
  String get recommending => 'Recommending...';

  @override
  String get travelPlanning => 'Travel Planning';

  @override
  String get selectScheme => 'Select Plan';

  @override
  String get smartRecommend => 'Smart Recommend';

  @override
  String get smartRecommendSubtitle => 'Auto-select based on weather';

  @override
  String get sunnyOnly50 => 'Sunny Only (50 Tokens)';

  @override
  String get sunnySubtitle => 'Outdoor activities';

  @override
  String get rainyOnly50 => 'Rainy Only (50 Tokens)';

  @override
  String get rainySubtitle => 'Indoor activities';

  @override
  String get dualScheme100 => 'Dual Plan (100 Tokens)';

  @override
  String get dualSubtitle => 'Both sunny and rainy plans';
}
