import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';

import '../../services/api_service.dart';
import '../../providers/token_provider.dart';
import '../../providers/learning_mode_provider.dart';
import '../../providers/preference_mode_provider.dart';
import '../../widgets/liquid_glass.dart';
import '../../l10n/app_localizations.dart';
import '../../models/learning_mode.dart';

/// 智能餐饮助手页面
class DiningScreen extends StatefulWidget {
  const DiningScreen({super.key, this.initialRestaurantName});

  final String? initialRestaurantName;

  @override
  State<DiningScreen> createState() => _DiningScreenState();
}

class _DiningScreenState extends State<DiningScreen> {
  final ImagePicker _picker = ImagePicker();
  final _budgetController = TextEditingController();
  final _caloriesController = TextEditingController();
  final _healthPreferenceController = TextEditingController(); // 新增:健康偏好输入
  final _dailyStatusController = TextEditingController(); // 新增:当天状态输入
  final _manualDishesController = TextEditingController(); // 新增:手动输入菜品
  final _foodQuestionController = TextEditingController();
  File? _imageFile;
  File? _foodPhotoFile;
  bool _isAnalyzing = false;
  bool _isFoodPhotoAnalyzing = false;
  Map<String, dynamic>? _result;
  Map<String, dynamic>? _foodPhotoResult;
  LearningInsights? _learningInsights;

  // 新增:选中的菜品(用于计算卡路里)
  final Set<String> _selectedDishes = {};
  bool _isAddingToCalories = false;

  // 输入模式: 'image' 或 'manual'
  String _inputMode = 'image';

  // 使用英文作为内部值，这样不受语言切换影响
  final List<String> _tagKeys = [
    'lowoilsalt',
    'sugarcontrol',
    'lowfat',
    'highprotein',
    'vegetarian',
  ];
  final Set<String> _selectedTags = {};

  String _recommendationMode = 'standard'; // exploratory/conservative/standard

  // 新增：当天状态
  final Set<String> _dailyStatus = {};
  List<String> _getAvailableStatusLabels(AppLocalizations l10n) => [
    l10n.sick, l10n.trainingDay, l10n.dinnerParty, l10n.stayUpLate, l10n.exam, l10n.busyWork,
  ];

  // 今日卡路里数据
  Map<String, dynamic>? _todayCalories;
  bool _isLoadingCalories = false;

  @override
  void initState() {
    super.initState();
    _loadTodayCalories();
  }

  Future<void> _loadTodayCalories() async {
    if (!mounted) return;
    setState(() {
      _isLoadingCalories = true;
    });

    try {
      final apiService = ApiService();
      final result = await apiService.getTodayCalories();

      if (result != null && mounted) {
        setState(() {
          _todayCalories = result;
        });
      }
    } catch (e) {
      debugPrint('加载今日卡路里失败: $e');
    } finally {
      if (mounted) {
        setState(() {
          _isLoadingCalories = false;
        });
      }
    }
  }

  @override
  void dispose() {
    _budgetController.dispose();
    _caloriesController.dispose();
    _healthPreferenceController.dispose();
    _dailyStatusController.dispose();
    _manualDishesController.dispose();
    _foodQuestionController.dispose();
    super.dispose();
  }

  Future<void> _pickImage(ImageSource source) async {
    try {
      final XFile? image = await _picker.pickImage(
        source: source,
        maxWidth: 1920,
        maxHeight: 1080,
        imageQuality: 85,
      );

      if (!mounted) return;

      if (image != null) {
        setState(() {
          _imageFile = File(image.path);
          _result = null;
        });
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.imageSelectionFailed(e.toString()))),
        );
      }
    }
  }

  Future<void> _analyzeMenu() async {
    if (!mounted) return;
    final l10n = AppLocalizations.of(context)!;

    // 检查输入
    if (_inputMode == 'image' && _imageFile == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.selectMenuImage)),
      );
      return;
    }

    if (_inputMode == 'manual' && _manualDishesController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.pleaseEnterDishName)),
      );
      return;
    }

    setState(() {
      _isAnalyzing = true;
    });

    try {
      String base64Image = '';

      // 如果是图片模式,读取图片
      if (_inputMode == 'image' && _imageFile != null) {
        final bytes = await _imageFile!.readAsBytes();
        base64Image = base64Encode(bytes);
      } else if (_inputMode == 'manual') {
        // 手动输入模式:构造一个文本"图片"
        // 将菜品列表转换为模拟的菜单文本
        final dishes = _manualDishesController.text.trim();
        base64Image = base64Encode(utf8.encode('手动输入菜品:\n$dishes'));
      }

      // 解析预算和卡路里
      int? budget;
      int? targetCals;

      if (_budgetController.text.trim().isNotEmpty) {
        budget = int.tryParse(_budgetController.text.trim());
      }

      if (_caloriesController.text.trim().isNotEmpty) {
        targetCals = int.tryParse(_caloriesController.text.trim());
      }

      // 解析健康偏好和当天状态
      List<String>? healthPreferences;
      List<String>? dailyStatusList;

      if (_healthPreferenceController.text.trim().isNotEmpty) {
        healthPreferences = _healthPreferenceController.text
            .trim()
            .split(RegExp(r'[,，、]'))
            .map((e) => e.trim())
            .where((e) => e.isNotEmpty)
            .toList();
      }

      if (_dailyStatusController.text.trim().isNotEmpty) {
        dailyStatusList = _dailyStatusController.text
            .trim()
            .split(RegExp(r'[,，、]'))
            .map((e) => e.trim())
            .where((e) => e.isNotEmpty)
            .toList();
      }

      // 调用 API
      final apiService = ApiService();
      final learningMode = context.read<LearningModeProvider>().isLearningMode;

      final result = await apiService.recognizeMenu(
        imageBase64: base64Image,
        userTags: healthPreferences, // 使用输入框的数据
        learningMode: learningMode,
        recommendationMode: _recommendationMode,
        dailyStatus: dailyStatusList, // 使用输入框的数据
        mealBudget: budget,
        targetCalories: targetCals,
      );

      if (!mounted) return;

      if (result != null && result['success'] == true) {
        setState(() {
          _result = result;
          // 解析学习模式数据
          if (result['learning_insights'] != null) {
            _learningInsights =
                LearningInsights.fromJson(result['learning_insights']);
          } else {
            _learningInsights = null;
          }
        });

        // 更新 Token 余额
        if (mounted) {
          context.read<TokenProvider>().loadBalance();
        }

        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.analysisComplete)),
        );
      } else {
        throw Exception(l10n.error);
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.analysisFailed(e.toString()))),
        );
      }
    } finally {
      if (!mounted) return;
      setState(() {
        _isAnalyzing = false;
      });
    }
  }

  Future<void> _pickFoodPhoto(ImageSource source) async {
    try {
      final XFile? image = await _picker.pickImage(
        source: source,
        maxWidth: 1920,
        maxHeight: 1080,
        imageQuality: 85,
      );
      if (!mounted) return;
      if (image != null) {
        setState(() {
          _foodPhotoFile = File(image.path);
          _foodPhotoResult = null;
        });
      }
    } catch (e) {
      if (!mounted) return;
      final l10n = AppLocalizations.of(context)!;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.selectFoodImageFailed(e.toString()))),
      );
    }
  }

  Future<void> _analyzeFoodPhoto() async {
    if (!mounted) return;
    final l10n = AppLocalizations.of(context)!;
    if (_foodPhotoFile == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.pleaseUploadFoodPhoto)),
      );
      return;
    }

    setState(() {
      _isFoodPhotoAnalyzing = true;
    });

    try {
      final bytes = await _foodPhotoFile!.readAsBytes();
      final imageBase64 = base64Encode(bytes);
      final apiService = ApiService();
      final result = await apiService.analyzeFoodPhoto(
        imageBase64: imageBase64,
        question: _foodQuestionController.text.trim(),
      );

      if (!mounted) return;
      if (result != null && result['success'] == true) {
        setState(() {
          _foodPhotoResult = result;
        });
        context.read<TokenProvider>().loadBalance();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.foodAnalysisComplete)),
        );
      } else {
        throw Exception('Result empty or failed');
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.foodAnalysisFailed(e.toString()))),
      );
    } finally {
      if (!mounted) return;
      setState(() {
        _isFoodPhotoAnalyzing = false;
      });
    }
  }

  static const _primaryText = Color(0xFF1C1C1E);
  static const _secondaryText = Color(0xFF8E8E93);
  static const _pageBg = Color(0xFFE8ECF4);
  static const _accentBlue = Color(0xFF007AFF);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      backgroundColor: _pageBg,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildTopBar(context, l10n),
              const SizedBox(height: 16),

              if ((widget.initialRestaurantName ?? '').isNotEmpty) ...[
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFEAF4FF),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    l10n.restaurantRedirect(widget.initialRestaurantName!),
                    style: const TextStyle(
                      color: Color(0xFF24507A),
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
                const SizedBox(height: 12),
              ],

              if (_todayCalories != null) _buildTodayCaloriesCard(),
              if (_todayCalories != null) const SizedBox(height: 16),

              _buildFoodPhotoOperationBox(),
              const SizedBox(height: 20),

              // 拍摄或上传菜单图片
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(vertical: 44, horizontal: 20),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(28),
                  color: const Color(0xFFE4E9F1),
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.6),
                    width: 1.2,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFFB0BEC5).withValues(alpha: 0.4),
                      blurRadius: 16,
                      offset: const Offset(4, 6),
                    ),
                    BoxShadow(
                      color: Colors.white.withValues(alpha: 0.85),
                      blurRadius: 14,
                      offset: const Offset(-4, -4),
                    ),
                  ],
                ),
                child: Column(
                  children: [
                    Container(
                      width: 76,
                      height: 76,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: const LinearGradient(
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                          colors: [
                            Color(0xFFF8FAFE),
                            Color(0xFFE8ECF4),
                          ],
                        ),
                        boxShadow: [
                          BoxShadow(
                            color: const Color(0xFFB0BEC5).withValues(alpha: 0.45),
                            blurRadius: 12,
                            offset: const Offset(3, 5),
                          ),
                          BoxShadow(
                            color: Colors.white.withValues(alpha: 0.95),
                            blurRadius: 10,
                            offset: const Offset(-3, -3),
                          ),
                        ],
                      ),
                      child: const Icon(Icons.add_rounded,
                          size: 34, color: Color(0xFF7A8699)),
                    ),
                    const SizedBox(height: 22),
                    Text(
                      l10n.scanMenu,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        color: _primaryText,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      l10n.scanMenuDesc,
                      style: const TextStyle(
                        color: Color(0xFFA0AABC),
                        fontSize: 14,
                        height: 1.4,
                      ),
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),

              // ▎推荐模式
              _buildSectionHeader(
                  l10n.recommendationMode, const Color(0xFF007AFF)),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: _buildRecommendationModeChip(
                      icon: '🔍',
                      label: l10n.explorerMode,
                      subtitle: l10n.explorerSubtitle,
                      value: 'exploratory',
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _buildRecommendationModeChip(
                      icon: '👤',
                      label: l10n.recommendedMode,
                      subtitle: l10n.recommendedSubtitle,
                      value: 'conservative',
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _buildRecommendationModeChip(
                      icon: '⚖️',
                      label: l10n.balancedMode,
                      subtitle: l10n.balancedSubtitle,
                      value: 'standard',
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),

              // ▎选择健康偏好（可选）
              _buildSectionHeader(
                  l10n.selectHealthPreferences, const Color(0xFFFF3B30)),
              const SizedBox(height: 12),
              _elevatedCard(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(28),
                        color: const Color(0xFFF2F4F8),
                        border: Border.all(
                          color: const Color(0xFFE0E4EC),
                          width: 0.8,
                        ),
                      ),
                      child: TextField(
                        controller: _healthPreferenceController,
                        decoration: InputDecoration(
                          hintText: l10n.preferencesHintShort,
                          hintStyle: const TextStyle(
                            color: Color(0xFFB0B8C4),
                            fontSize: 14,
                          ),
                          border: InputBorder.none,
                          contentPadding: const EdgeInsets.symmetric(
                              horizontal: 16, vertical: 14),
                          prefixIcon: const Padding(
                            padding: EdgeInsets.only(left: 14, right: 8),
                            child: Icon(Icons.favorite,
                                color: Color(0xFFFF6B6B), size: 20),
                          ),
                          prefixIconConstraints:
                              const BoxConstraints(minWidth: 0, minHeight: 0),
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [
                        _buildHealthTagChip(l10n.healthTagLowOilSalt,
                            _healthPreferenceController),
                        _buildHealthTagChip(l10n.healthTagSugarControl,
                            _healthPreferenceController),
                        _buildHealthTagChip(
                            l10n.healthTagLowFat, _healthPreferenceController),
                        _buildHealthTagChip(l10n.healthTagHighProtein,
                            _healthPreferenceController),
                        _buildHealthTagChip(l10n.healthTagVegetarian,
                            _healthPreferenceController),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 24),

              // ▎预算和管理
              _buildSectionHeader(
                  l10n.budgetAndCalories, const Color(0xFF34C759)),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: _buildBudgetMiniCard(
                      icon: Icons.attach_money,
                      iconBgColor: const Color(0xFFE8F5E9),
                      iconColor: const Color(0xFF34C759),
                      label: l10n.mealBudget,
                      controller: _budgetController,
                      prefix: '¥ ',
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildBudgetMiniCard(
                      icon: Icons.adjust,
                      iconBgColor: const Color(0xFFFFF3E0),
                      iconColor: Colors.orange,
                      label: l10n.targetCalories,
                      controller: _caloriesController,
                      suffix: ' kcal',
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),

              // 拍摄菜单 大按钮
              if (_imageFile == null) ...[
                _buildGradientActionButton(
                  onPressed: () => _pickImage(ImageSource.camera),
                  icon: Icons.camera_alt,
                  label: l10n.captureMenu,
                ),
                const SizedBox(height: 12),
                _buildGradientActionButton(
                  onPressed: () => _pickImage(ImageSource.gallery),
                  icon: Icons.photo_library,
                  label: l10n.chooseFromGalleryMenu,
                  isOutlined: true,
                ),
              ],

              if (_imageFile != null) ...[
                _elevatedCard(
                  padding: EdgeInsets.zero,
                  child: Column(
                    children: [
                      ClipRRect(
                        borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(28)),
                        child: Image.file(_imageFile!, fit: BoxFit.cover),
                      ),
                      Padding(
                        padding: const EdgeInsets.all(14),
                        child: Row(
                          children: [
                            Expanded(
                              child: _buildGradientActionButton(
                                onPressed: _isAnalyzing ? null : _analyzeMenu,
                                icon: Icons.analytics_rounded,
                                label: _isAnalyzing
                                    ? l10n.analyzing
                                    : l10n.startAnalysis,
                              ),
                            ),
                            const SizedBox(width: 10),
                            Container(
                              width: 48,
                              height: 48,
                              decoration: BoxDecoration(
                                color: const Color(0xFFF2F4F8),
                                borderRadius: BorderRadius.circular(16),
                              ),
                              child: IconButton(
                                onPressed: () {
                                  setState(() {
                                    _imageFile = null;
                                    _result = null;
                                  });
                                },
                                icon: const Icon(Icons.close_rounded,
                                    color: Color(0xFF8E99A8)),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ],

              // 手动输入 (仅在manual模式)
              if (_inputMode == 'manual') ...[
                const SizedBox(height: 16),
                _elevatedCard(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.restaurant,
                              size: 20, color: _secondaryText),
                          const SizedBox(width: 8),
                          Text(l10n.inputDishes,
                              style: const TextStyle(
                                  fontWeight: FontWeight.bold,
                                  fontSize: 15,
                                  color: _primaryText)),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Container(
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(16),
                          color: const Color(0xFFF5F5FA),
                        ),
                        child: TextField(
                          controller: _manualDishesController,
                          maxLines: 4,
                          decoration: InputDecoration(
                            hintText: l10n.dishesHint,
                            hintStyle: TextStyle(
                                color: _secondaryText.withValues(alpha: 0.72)),
                            border: InputBorder.none,
                            contentPadding: const EdgeInsets.all(14),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                _buildGradientActionButton(
                  onPressed: _isAnalyzing ? null : _analyzeMenu,
                  icon: Icons.analytics,
                  label: _isAnalyzing ? l10n.analyzing : l10n.startAnalysis,
                ),
              ],

              // 分析结果
              if (_result != null) ...[
                const SizedBox(height: 24),
                if (_result!['recommendation_reason'] != null)
                  _buildRecommendationReason(),
                if (_result!['budget_summary'] != null) _buildBudgetSummary(),
                if (_result!['calorie_summary'] != null) _buildCalorieSummary(),
                if (_learningInsights != null) _buildDiningLearningInsights(),
                _buildResultSection(),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildFoodPhotoOperationBox() {
    final l10n = AppLocalizations.of(context)!;
    final items = (_foodPhotoResult?['items'] as List?) ?? [];
    return _elevatedCard(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF7C6BFF), Color(0xFF5E6AD2)],
                  ),
                  borderRadius: BorderRadius.circular(11),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF5E6AD2).withValues(alpha: 0.3),
                      blurRadius: 8,
                      offset: const Offset(0, 3),
                    ),
                  ],
                ),
                child: const Icon(Icons.photo_camera_back_rounded,
                    color: Colors.white, size: 18),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.foodPhotoAnalysis,
                      style: const TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w700,
                        color: _primaryText,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      l10n.foodPhotoDesc,
                      style: const TextStyle(color: _secondaryText, fontSize: 12),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          // Input field
          LiquidGlassCard(
            borderRadius: 18,
            padding: EdgeInsets.zero,
            enableShadow: false,
            fillOpacity: 0.55,
            child: TextField(
              controller: _foodQuestionController,
              style: const TextStyle(fontSize: 14, color: _primaryText),
              decoration: InputDecoration(
                hintText: l10n.foodQuestionHint,
                hintStyle: const TextStyle(color: _secondaryText, fontSize: 13),
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              ),
            ),
          ),
          const SizedBox(height: 14),
          // Camera + Gallery buttons
          Row(
            children: [
              Expanded(
                child: _buildGradientActionButton(
                  onPressed: _isFoodPhotoAnalyzing ? null : () => _pickFoodPhoto(ImageSource.camera),
                  icon: Icons.camera_alt_rounded,
                  label: l10n.captureFood,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: _buildGradientActionButton(
                  onPressed: _isFoodPhotoAnalyzing ? null : () => _pickFoodPhoto(ImageSource.gallery),
                  icon: Icons.photo_library_rounded,
                  label: l10n.chooseFromGalleryFood,
                  isOutlined: true,
                ),
              ),
            ],
          ),
          // Photo preview + analyze button
          if (_foodPhotoFile != null) ...[
            const SizedBox(height: 16),
            ClipRRect(
              borderRadius: BorderRadius.circular(18),
              child: Image.file(
                _foodPhotoFile!,
                height: 180,
                width: double.infinity,
                fit: BoxFit.cover,
              ),
            ),
            const SizedBox(height: 12),
            _buildGradientActionButton(
              onPressed: _isFoodPhotoAnalyzing ? null : _analyzeFoodPhoto,
              icon: Icons.query_stats_rounded,
              label: _isFoodPhotoAnalyzing ? l10n.analyzing : l10n.startFoodAnalysis,
            ),
          ],
          // Results
          if (_foodPhotoResult != null) ...[
            const SizedBox(height: 18),
            if ((_foodPhotoResult?['scene_summary'] as String?) != null)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                decoration: BoxDecoration(
                  color: const Color(0xFFE8F5E9).withValues(alpha: 0.5),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(
                    color: const Color(0xFFC8E6C9).withValues(alpha: 0.5),
                  ),
                ),
                child: Text(
                  _foodPhotoResult?['scene_summary'] as String,
                  style: const TextStyle(
                    color: Color(0xFF2E7D32),
                    fontWeight: FontWeight.w600,
                    fontSize: 14,
                    height: 1.5,
                  ),
                ),
              ),
            const SizedBox(height: 10),
            ...items.map((item) {
              final map = item as Map<String, dynamic>;
              final ingredients = ((map['estimated_ingredients'] as List?) ?? []).map((e) => e.toString()).join('、');
              final nutritionMap = (map['nutrition_sources'] as Map?)?.cast<String, dynamic>() ?? <String, dynamic>{};
              final proteins = ((nutritionMap['protein'] as List?) ?? []).map((e) => e.toString()).join('、');
              final carbs = ((nutritionMap['carbohydrates'] as List?) ?? []).map((e) => e.toString()).join('、');
              final fats = ((nutritionMap['fat'] as List?) ?? []).map((e) => e.toString()).join('、');
              final price = (map['estimated_price_range'] as List?) ?? [];
              String priceText = l10n.unknown;
              if (price.length >= 2) {
                priceText = '${price[0]} - ${price[1]} ${map['currency'] ?? 'CNY'}';
              }
              return Padding(
                padding: const EdgeInsets.only(top: 10),
                child: LiquidGlassCard(
                  borderRadius: 18,
                  padding: const EdgeInsets.all(16),
                  enableShadow: false,
                  fillOpacity: 0.55,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        map['food_name']?.toString() ?? l10n.unidentifiedFood,
                        style: const TextStyle(
                          fontWeight: FontWeight.w700,
                          color: _primaryText,
                          fontSize: 16,
                        ),
                      ),
                      const SizedBox(height: 10),
                      _buildFoodInfoRow(l10n.ingredientEstimate, ingredients),
                      _buildFoodInfoRow(l10n.proteinSource, proteins.isEmpty ? l10n.unidentified : proteins),
                      _buildFoodInfoRow(l10n.carbSource, carbs.isEmpty ? l10n.unidentified : carbs),
                      _buildFoodInfoRow(l10n.fatSource, fats.isEmpty ? l10n.unidentified : fats),
                      _buildFoodInfoRow(l10n.reasonablePrice, priceText),
                    ],
                  ),
                ),
              );
            }),
          ],
        ],
      ),
    );
  }

  Widget _buildFoodInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '$label：',
            style: const TextStyle(
              fontSize: 13,
              color: _secondaryText,
              fontWeight: FontWeight.w500,
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                fontSize: 13,
                color: _primaryText,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildTopBar(BuildContext context, AppLocalizations l10n) {
    return SizedBox(
      height: 52,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: GestureDetector(
              onTap: () => context.pop(),
              child: Container(
                width: 46,
                height: 46,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withValues(alpha: 0.85),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF9BAEC8).withValues(alpha: 0.2),
                      blurRadius: 12,
                      offset: const Offset(0, 4),
                    ),
                  ],
                ),
                child: const Icon(
                  Icons.chevron_left_rounded,
                  color: Color(0xFF3A4A5C),
                  size: 26,
                ),
              ),
            ),
          ),
          Center(
            child: Text(
              l10n.intelligentDining,
              style: const TextStyle(
                color: Color(0xFF2C3E50),
                fontSize: 20,
                fontWeight: FontWeight.w800,
                letterSpacing: 0.5,
              ),
            ),
          ),
          Align(
            alignment: Alignment.centerRight,
            child: _buildLearningModeToggle(),
          ),
        ],
      ),
    );
  }

  Widget _elevatedCard({
    required Widget child,
    EdgeInsetsGeometry? padding,
    EdgeInsetsGeometry? margin,
    Color? color,
  }) {
    return LiquidGlassCard(
      borderRadius: 28,
      padding: padding ?? const EdgeInsets.all(20),
      margin: margin,
      width: double.infinity,
      child: child,
    );
  }

  Widget _buildSectionHeader(String title, Color barColor) {
    return Row(
      children: [
        Container(
          width: 4.5,
          height: 22,
          decoration: BoxDecoration(
            color: barColor,
            borderRadius: BorderRadius.circular(2.5),
          ),
        ),
        const SizedBox(width: 10),
        Text(
          title,
          style: const TextStyle(
            fontSize: 17,
            fontWeight: FontWeight.w700,
            color: _primaryText,
            letterSpacing: 0.2,
          ),
        ),
      ],
    );
  }

  Widget _buildBudgetMiniCard({
    required IconData icon,
    required Color iconBgColor,
    required Color iconColor,
    required String label,
    required TextEditingController controller,
    String prefix = '',
    String suffix = '',
  }) {
    return GestureDetector(
      onTap: () {
        showDialog(
          context: context,
          builder: (ctx) {
            final l10n = AppLocalizations.of(ctx)!;
            final tmpController = TextEditingController(text: controller.text);
            return AlertDialog(
              title: Text(label),
              content: TextField(
                controller: tmpController,
                keyboardType: TextInputType.number,
                autofocus: true,
                decoration: InputDecoration(
                  hintText: l10n.enterValueHint,
                  border: const OutlineInputBorder(),
                  prefix: prefix.isNotEmpty ? Text(prefix) : null,
                  suffix: suffix.isNotEmpty ? Text(suffix) : null,
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx),
                  child: Text(l10n.cancel),
                ),
                TextButton(
                  onPressed: () {
                    controller.text = tmpController.text;
                    Navigator.pop(ctx);
                    setState(() {});
                  },
                  child: Text(l10n.confirm),
                ),
              ],
            );
          },
        );
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(100),
          color: Colors.white.withValues(alpha: 0.92),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.6),
            width: 1,
          ),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF9BAEC8).withValues(alpha: 0.15),
              blurRadius: 16,
              offset: const Offset(0, 5),
            ),
            BoxShadow(
              color: Colors.white.withValues(alpha: 0.6),
              blurRadius: 6,
              offset: const Offset(0, -2),
            ),
          ],
        ),
        child: Row(
          children: [
            Container(
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                color: iconBgColor,
                shape: BoxShape.circle,
              ),
              child: Icon(icon, color: iconColor, size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label,
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF8E99A8),
                        fontWeight: FontWeight.w500,
                      )),
                  const SizedBox(height: 2),
                  Text(
                    controller.text.isEmpty
                        ? '$prefix--$suffix'
                        : '$prefix${controller.text}$suffix',
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGradientActionButton({
    required VoidCallback? onPressed,
    required IconData icon,
    required String label,
    bool isOutlined = false,
  }) {
    if (isOutlined) {
      return Container(
        width: double.infinity,
        height: 58,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(28),
          color: Colors.white.withValues(alpha: 0.9),
          border: Border.all(
            color: const Color(0xFFFFB74D).withValues(alpha: 0.6),
            width: 1.5,
          ),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFF9BAEC8).withValues(alpha: 0.08),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: onPressed,
            borderRadius: BorderRadius.circular(28),
            child: Center(
              child: Text(
                label,
                style: const TextStyle(
                  color: Color(0xFFE8870E),
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ),
        ),
      );
    }
    return Container(
      width: double.infinity,
      height: 58,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(28),
        gradient: const LinearGradient(
          colors: [Color(0xFFFFB020), Color(0xFFFF8C00)],
          begin: Alignment.centerLeft,
          end: Alignment.centerRight,
        ),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFFFF9500).withValues(alpha: 0.35),
            blurRadius: 16,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onPressed,
          borderRadius: BorderRadius.circular(28),
          child: Center(
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(icon, color: Colors.white, size: 22),
                const SizedBox(width: 10),
                Text(
                  label,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.3,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildResultSection() {
    final l10n = AppLocalizations.of(context)!;
    final dishes = _result?['dishes'] as List? ?? [];
    final recommendations = _result?['recommendations'] as List? ?? [];
    final warnings = _result?['allergy_warnings'] as List? ?? [];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // 过敏警告
        if (warnings.isNotEmpty) ...[
          _elevatedCard(
            color: const Color(0xFFFFF0F0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(Icons.warning, color: Colors.red.shade700),
                    const SizedBox(width: 8),
                    Text(
                      l10n.allergyWarnings,
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Colors.red.shade700,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                ...warnings.map((warning) {
                  final warningMap = warning as Map<String, dynamic>? ?? {};
                  final allergensList = (warningMap['allergens'] as List?)
                          ?.map((e) => e.toString())
                          .toList() ??
                      [];
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text(
                      '• ${l10n.containsAllergens(warningMap['dish_name'] ?? '', allergensList.join(', '))}',
                      style: TextStyle(color: Colors.red.shade700),
                    ),
                  );
                }),
              ],
            ),
          ),
          const SizedBox(height: 16),
        ],

        // 推荐菜品
        if (recommendations.isNotEmpty) ...[
          _buildSectionHeader(l10n.recommendedForYou, const Color(0xFF34C759)),
          const SizedBox(height: 10),
          ...recommendations
              .map((dish) => _buildDishCard(dish, isRecommended: true)),
          const SizedBox(height: 16),
        ],

        // 所有菜品
        _buildSectionHeader(l10n.identifiedDishes, const Color(0xFF007AFF)),
        const SizedBox(height: 10),
        ...dishes.map((dish) => _buildDishCard(dish)),

        // 添加到今日卡路里按钮
        if (_selectedDishes.isNotEmpty) ...[
          const SizedBox(height: 16),
          _buildAddToCaloriesButton(),
        ],
      ],
    );
  }

  /// 构建"添加到今日卡路里"按钮
  Widget _buildAddToCaloriesButton() {
    final l10n = AppLocalizations.of(context)!;
    final totalCalories = _calculateSelectedCalories();

    return _elevatedCard(
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.selectedDishes,
                    style: const TextStyle(fontSize: 14, color: _secondaryText),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    l10n.dishCountLabel(_selectedDishes.length),
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    l10n.totalCalories,
                    style: const TextStyle(fontSize: 14, color: _secondaryText),
                  ),
                  const SizedBox(height: 4),
                  Row(
                    children: [
                      Icon(
                        Icons.local_fire_department,
                        color: Colors.orange.shade700,
                        size: 24,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        '$totalCalories',
                        style: TextStyle(
                          fontSize: 24,
                          fontWeight: FontWeight.bold,
                          color: Colors.orange.shade700,
                        ),
                      ),
                      Text(
                        ' ${l10n.kcalShort}',
                        style: TextStyle(
                          fontSize: 16,
                          color: Colors.orange.shade700,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 16),
          _buildGradientActionButton(
            onPressed: _isAddingToCalories ? null : _addToTodayCalories,
            icon: Icons.add_circle_rounded,
            label:
                _isAddingToCalories ? l10n.adding : l10n.addToTodayCalories,
          ),
        ],
      ),
    );
  }

  /// 计算选中菜品的总卡路里
  int _calculateSelectedCalories() {
    int total = 0;
    final dishes = _result?['dishes'] as List? ?? [];
    final recommendations = _result?['recommendations'] as List? ?? [];
    final allDishes = [...recommendations, ...dishes];

    for (final dishName in _selectedDishes) {
      final dish = allDishes.firstWhere(
        (d) => d['name'] == dishName,
        orElse: () => <String, dynamic>{},
      );

      final calories = dish['estimated_calories'];
      if (calories != null) {
        if (calories is num) {
          total += calories.toInt();
        } else {
          total += int.tryParse(calories.toString()) ?? 0;
        }
      }
    }

    return total;
  }

  /// 添加选中菜品到今日卡路里记录
  Future<void> _addToTodayCalories() async {
    if (_selectedDishes.isEmpty) return;
    final l10n = AppLocalizations.of(context)!;

    setState(() {
      _isAddingToCalories = true;
    });

    try {
      final totalCalories = _calculateSelectedCalories();
      final apiService = ApiService();

      // 调用API添加卡路里记录
      final result = await apiService.trackCalories(
        consumedCalories: totalCalories,
      );

      if (result != null && mounted) {
        // 刷新今日卡路里数据
        await _loadTodayCalories();

        // 清空选择
        setState(() {
          _selectedDishes.clear();
        });

        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(l10n.addCaloriesSuccess(totalCalories.toString())),
            backgroundColor: Colors.green,
          ),
        );
      }
    } catch (e) {
      debugPrint('添加卡路里失败: $e');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(l10n.addCaloriesFailed(e.toString())),
            backgroundColor: Colors.red,
          ),
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _isAddingToCalories = false;
        });
      }
    }
  }

  Widget _buildDishCard(Map<String, dynamic> dish,
      {bool isRecommended = false}) {
    final l10n = AppLocalizations.of(context)!;
    final dishName = dish['name'] ?? l10n.unknownDish;
    final isSelected = _selectedDishes.contains(dishName);
    final calories = dish['estimated_calories'];
    final isFiltered = dish['filtered_out'] == true;
    final filterReasons = (dish['filter_reasons'] as List?)
        ?.map((e) => e.toString())
        .toList() ?? [];

    return GestureDetector(
      onTap: isFiltered
          ? null
          : () {
              setState(() {
                if (isSelected) {
                  _selectedDishes.remove(dishName);
                } else {
                  _selectedDishes.add(dishName);
                }
              });
            },
      child: Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Stack(
          children: [
            DecoratedBox(
              decoration: isFiltered
                  ? BoxDecoration(
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(
                        color: Colors.red.shade400,
                        width: 2,
                      ),
                    )
                  : const BoxDecoration(),
              child: LiquidGlassCard(
                borderRadius: 20,
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
                fillOpacity: isSelected ? 0.90 : 0.72,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        if (!isFiltered) ...[
                          Container(
                            width: 24,
                            height: 24,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(7),
                              color: isSelected
                                  ? const Color(0xFF34C759)
                                  : Colors.transparent,
                              border: Border.all(
                                color: isSelected
                                    ? const Color(0xFF34C759)
                                    : const Color(0xFFBCC5D3),
                                width: 2,
                              ),
                              boxShadow: isSelected
                                  ? [
                                      BoxShadow(
                                        color: const Color(0xFF34C759).withValues(alpha: 0.3),
                                        blurRadius: 6,
                                        offset: const Offset(0, 2),
                                      ),
                                    ]
                                  : [],
                            ),
                            child: isSelected
                                ? const Icon(Icons.check_rounded,
                                    size: 16, color: Colors.white)
                                : null,
                          ),
                        ] else ...[
                          Icon(Icons.block_rounded,
                              size: 22, color: Colors.red.shade600),
                        ],
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                dishName,
                                style: TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w700,
                                  color: isFiltered
                                      ? const Color(0xFF9AA0AE)
                                      : _primaryText,
                                  decoration: isFiltered
                                      ? TextDecoration.lineThrough
                                      : null,
                                  decorationColor: Colors.red.shade300,
                                ),
                              ),
                              if (calories != null) ...[
                                const SizedBox(height: 4),
                                Row(
                                  children: [
                                    const Icon(Icons.local_fire_department_rounded,
                                        size: 15, color: Color(0xFFFF9500)),
                                    const SizedBox(width: 4),
                                    Text(
                                      l10n.caloriesValue(calories.toString()),
                                      style: const TextStyle(
                                        color: Color(0xFFFF9500),
                                        fontWeight: FontWeight.w600,
                                        fontSize: 13,
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                              if (dish['tags'] != null &&
                                  dish['tags'] is List &&
                                  (dish['tags'] as List).isNotEmpty) ...[
                                const SizedBox(height: 8),
                                Wrap(
                                  spacing: 6,
                                  runSpacing: 6,
                                  children: (dish['tags'] as List)
                                      .map((tag) => Container(
                                            padding: const EdgeInsets.symmetric(
                                                horizontal: 10, vertical: 4),
                                            decoration: BoxDecoration(
                                              color: const Color(0xFF007AFF)
                                                  .withValues(alpha: 0.08),
                                              borderRadius: BorderRadius.circular(12),
                                              border: Border.all(
                                                color: const Color(0xFF007AFF)
                                                    .withValues(alpha: 0.15),
                                              ),
                                            ),
                                            child: Text(
                                              tag.toString(),
                                              style: const TextStyle(
                                                fontSize: 11,
                                                color: Color(0xFF007AFF),
                                                fontWeight: FontWeight.w500,
                                              ),
                                            ),
                                          ))
                                      .toList(),
                                ),
                              ],
                            ],
                          ),
                        ),
                        if (isRecommended)
                          Container(
                            padding: const EdgeInsets.symmetric(
                                horizontal: 10, vertical: 5),
                            decoration: BoxDecoration(
                              gradient: const LinearGradient(
                                colors: [Color(0xFF34C759), Color(0xFF2DB94D)],
                              ),
                              borderRadius: BorderRadius.circular(14),
                              boxShadow: [
                                BoxShadow(
                                  color: const Color(0xFF34C759).withValues(alpha: 0.3),
                                  blurRadius: 6,
                                  offset: const Offset(0, 2),
                                ),
                              ],
                            ),
                            child: Text(
                              l10n.recommended,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                      ],
                    ),
                    if (isFiltered && filterReasons.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                        decoration: BoxDecoration(
                          color: Colors.red.shade50,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: Colors.red.shade200,
                          ),
                        ),
                        child: Row(
                          children: [
                            Icon(Icons.warning_amber_rounded,
                                size: 16, color: Colors.red.shade700),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(
                                filterReasons.join('；'),
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.red.shade700,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ),
            if (isFiltered)
              Positioned.fill(
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(20),
                    color: Colors.white.withValues(alpha: 0.35),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildHealthTagChip(String text, TextEditingController controller) {
    final isActive = _selectedTags.contains(text);

    return GestureDetector(
      onTap: () {
        setState(() {
          if (isActive) {
            _selectedTags.remove(text);
            final current = controller.text.trim();
            final parts = current
                .split(RegExp(r'[、,，]'))
                .map((e) => e.trim())
                .where((e) => e.isNotEmpty && e != text)
                .toList();
            controller.text = parts.join('、');
          } else {
            _selectedTags.add(text);
            final currentText = controller.text.trim();
            if (currentText.isEmpty) {
              controller.text = text;
            } else if (!currentText.contains(text)) {
              controller.text = '$currentText、$text';
            }
          }
        });
      },
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 11),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(100),
          color: isActive ? _accentBlue : const Color(0xFFECEFF5),
          border: Border.all(
            color: isActive
                ? _accentBlue
                : Colors.white.withValues(alpha: 0.8),
            width: 1.2,
          ),
          boxShadow: isActive
              ? [
                  BoxShadow(
                    color: _accentBlue.withValues(alpha: 0.3),
                    blurRadius: 10,
                    offset: const Offset(0, 3),
                  ),
                ]
              : [
                  BoxShadow(
                    color: const Color(0xFFB0BEC5).withValues(alpha: 0.35),
                    blurRadius: 6,
                    offset: const Offset(2, 3),
                  ),
                  BoxShadow(
                    color: Colors.white.withValues(alpha: 0.9),
                    blurRadius: 6,
                    offset: const Offset(-2, -2),
                  ),
                ],
        ),
        child: Text(
          text,
          style: TextStyle(
            fontSize: 14,
            fontWeight: isActive ? FontWeight.w600 : FontWeight.w400,
            color: isActive ? Colors.white : const Color(0xFF4A5568),
          ),
        ),
      ),
    );
  }

  IconData _getModeIcon(String value) {
    switch (value) {
      case 'exploratory':
        return Icons.search_rounded;
      case 'conservative':
        return Icons.person_outline_rounded;
      case 'standard':
        return Icons.balance_rounded;
      default:
        return Icons.circle;
    }
  }

  Color _getModeColor(String value) {
    switch (value) {
      case 'exploratory':
        return const Color(0xFFE8A317); // amber/gold
      case 'conservative':
        return const Color(0xFF007AFF); // blue
      case 'standard':
        return const Color(0xFF34C759); // green
      default:
        return const Color(0xFF8E99A8);
    }
  }

  Color _getModeBgColor(String value) {
    switch (value) {
      case 'exploratory':
        return const Color(0xFFFFF3E0);
      case 'conservative':
        return const Color(0xFFE3F0FF);
      case 'standard':
        return const Color(0xFFE8F9ED);
      default:
        return const Color(0xFFF2F4F8);
    }
  }

  Color _getModeDarkColor(String value) {
    switch (value) {
      case 'exploratory':
        return const Color(0xFF8B6914);
      case 'conservative':
        return const Color(0xFF005EC4);
      case 'standard':
        return const Color(0xFF1E8E3E);
      default:
        return _primaryText;
    }
  }

  Widget _buildRecommendationModeChip({
    required String icon,
    required String label,
    required String subtitle,
    required String value,
  }) {
    final isSelected = _recommendationMode == value;
    final modeIcon = _getModeIcon(value);
    final modeColor = _getModeColor(value);
    final modeBg = _getModeBgColor(value);
    final modeDark = _getModeDarkColor(value);

    return GestureDetector(
      onTap: () {
        setState(() {
          _recommendationMode = value;
        });
        final l10n = AppLocalizations.of(context)!;
        String message = '';
        switch (value) {
          case 'exploratory':
            message = l10n.explorerModeSelected;
            break;
          case 'conservative':
            message = l10n.recommendedModeSelected;
            break;
          case 'standard':
            message = l10n.balancedModeSelected;
            break;
        }
        Provider.of<PreferenceModeProvider>(context, listen: false)
            .setMode(value);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text(message), duration: const Duration(seconds: 2)),
        );
      },
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(vertical: 18, horizontal: 8),
        decoration: BoxDecoration(
          color: isSelected
              ? Colors.white.withValues(alpha: 0.95)
              : Colors.white.withValues(alpha: 0.7),
          border: Border.all(
            color: isSelected ? modeColor : const Color(0xFFDDE2EA),
            width: isSelected ? 2.2 : 1,
          ),
          borderRadius: BorderRadius.circular(20),
          boxShadow: isSelected
              ? [
                  BoxShadow(
                    color: modeColor.withValues(alpha: 0.18),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  ),
                ]
              : [
                  BoxShadow(
                    color: const Color(0xFF9BAEC8).withValues(alpha: 0.08),
                    blurRadius: 8,
                    offset: const Offset(0, 2),
                  ),
                ],
        ),
        child: Column(
          children: [
            Container(
              width: 52,
              height: 52,
              decoration: BoxDecoration(
                color: isSelected ? modeBg : const Color(0xFFF2F4F8),
                borderRadius: BorderRadius.circular(16),
              ),
              alignment: Alignment.center,
              child: Icon(
                modeIcon,
                size: 26,
                color: isSelected ? modeColor : const Color(0xFF8E99A8),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                color: isSelected ? modeDark : _primaryText,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 3),
            Text(
              subtitle,
              style: TextStyle(
                fontSize: 11,
                color: isSelected
                    ? modeColor.withValues(alpha: 0.7)
                    : const Color(0xFFA0AABC),
              ),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }

  String _getHealthTagLabel(AppLocalizations l10n, String key) {
    switch (key) {
      case 'lowoilsalt':
        return l10n.healthTagLowOilSalt;
      case 'sugarcontrol':
        return l10n.healthTagSugarControl;
      case 'lowfat':
        return l10n.healthTagLowFat;
      case 'highprotein':
        return l10n.healthTagHighProtein;
      case 'vegetarian':
        return l10n.healthTagVegetarian;
      default:
        return key;
    }
  }

  Widget _buildLearningModeToggle() {
    return Consumer<LearningModeProvider>(
      builder: (context, provider, child) {
        final l10n = AppLocalizations.of(context)!;
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.7),
            borderRadius: BorderRadius.circular(24),
            boxShadow: [
              BoxShadow(
                color: const Color(0xFF9BAEC8).withValues(alpha: 0.12),
                blurRadius: 8,
                offset: const Offset(0, 2),
              ),
            ],
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                provider.isLearningMode
                    ? Icons.school
                    : Icons.psychology_outlined,
                size: 18,
                color: provider.isLearningMode
                    ? const Color(0xFFE8A317)
                    : const Color(0xFFB0B8C4),
              ),
              const SizedBox(width: 2),
              SizedBox(
                height: 28,
                child: FittedBox(
                  child: Switch(
                    value: provider.isLearningMode,
                    onChanged: (_) {
                      provider.toggleMode();
                      final message = provider.isLearningMode
                          ? l10n.learningModeOn
                          : l10n.normalMode;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          content: Text(message),
                          duration: const Duration(seconds: 1),
                        ),
                      );
                    },
                    activeTrackColor: const Color(0xFFFFD54F),
                    activeColor: Colors.white,
                    inactiveTrackColor: const Color(0xFFD8DCE2),
                    inactiveThumbColor: Colors.white,
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildDiningLearningInsights() {
    if (_learningInsights == null) return const SizedBox.shrink();

    final l10n = AppLocalizations.of(context)!;
    final isZh = Localizations.localeOf(context).languageCode == 'zh';

    return Column(
      children: [
        _elevatedCard(
          margin: const EdgeInsets.only(bottom: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.lightbulb, color: Colors.amber, size: 24),
                  const SizedBox(width: 8),
                  Text(
                    l10n.analysisInsights,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              // 决策标签
              if (_learningInsights!.decisionTags.isNotEmpty) ...[
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _learningInsights!.decisionTags.map((tagKey) {
                    // 确保 tagKey 是字符串类型
                    final tagKeyStr = tagKey.toString();
                    final tag = TagLibrary.tags[tagKeyStr];
                    if (tag == null) return const SizedBox.shrink();

                    return ActionChip(
                      avatar:
                          Text(tag.icon, style: const TextStyle(fontSize: 16)),
                      label: Text(tag.getName(isZh)),
                      onPressed: () => _showTagExplanation(tag, isZh),
                      backgroundColor: Colors.orange.shade50,
                    );
                  }).toList(),
                ),
                const SizedBox(height: 12),
              ],

              // 关键因素
              if (_learningInsights!.keyFactors.isNotEmpty) ...[
                const Divider(),
                const SizedBox(height: 12),
                Text(
                  l10n.keyFactors,
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                ..._learningInsights!.keyFactors.entries.map((entry) {
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.check_circle,
                            size: 16, color: Colors.green),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text('${entry.key}：${entry.value}'),
                        ),
                      ],
                    ),
                  );
                }),
              ],
            ],
          ),
        ),
        _buildDiningReasoningPanel(isZh),
      ],
    );
  }

  Widget _buildDiningReasoningPanel(bool isZh) {
    if (_learningInsights == null) return const SizedBox.shrink();

    final l10n = AppLocalizations.of(context)!;
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: LiquidGlassCard(
        borderRadius: 24,
        padding: EdgeInsets.zero,
        child: Theme(
          data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
          child: ExpansionTile(
            tilePadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
            childrenPadding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
            leading: Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xFFFFB020), Color(0xFFFF8C00)],
                ),
                borderRadius: BorderRadius.circular(10),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFFFF9500).withValues(alpha: 0.3),
                    blurRadius: 8,
                    offset: const Offset(0, 3),
                  ),
                ],
              ),
              child: const Icon(Icons.psychology_rounded,
                  color: Colors.white, size: 20),
            ),
            title: Text(
              l10n.viewAnalysisProcess,
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: Color(0xFF1C1C1E),
              ),
            ),
            children: [
              ..._learningInsights!.reasoningSteps
                  .asMap()
                  .entries
                  .map((entry) {
                final stepNumber = entry.key + 1;
                final stepText = entry.value.toString();
                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: 28,
                        height: 28,
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFFFFB020), Color(0xFFFF8C00)],
                          ),
                          borderRadius: BorderRadius.circular(9),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFFFF9500).withValues(alpha: 0.25),
                              blurRadius: 6,
                              offset: const Offset(0, 2),
                            ),
                          ],
                        ),
                        child: Center(
                          child: Text(
                            '$stepNumber',
                            style: const TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Colors.white,
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          stepText,
                          style: const TextStyle(
                            fontSize: 14,
                            height: 1.55,
                            color: Color(0xFF2C3E50),
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }),
              if (_learningInsights!.alternatives.isNotEmpty) ...[
                const SizedBox(height: 12),
                Container(
                  height: 1,
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      colors: [
                        const Color(0xFFD0DAEA).withValues(alpha: 0.0),
                        const Color(0xFFD0DAEA).withValues(alpha: 0.5),
                        const Color(0xFFD0DAEA).withValues(alpha: 0.0),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    const Icon(Icons.tips_and_updates_rounded,
                        size: 20, color: Color(0xFF34C759)),
                    const SizedBox(width: 8),
                    Text(
                      l10n.healthTips,
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 15,
                        color: Color(0xFF1C1C1E),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                ..._learningInsights!.alternatives.map((tip) {
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('•  ',
                            style: TextStyle(
                              color: Color(0xFF1C1C1E),
                              fontWeight: FontWeight.bold,
                              fontSize: 15,
                            )),
                        Expanded(
                          child: Text(
                            tip,
                            style: const TextStyle(
                              fontSize: 14,
                              height: 1.5,
                              color: Color(0xFF425466),
                            ),
                          ),
                        ),
                      ],
                    ),
                  );
                }),
              ],
            ],
          ),
        ),
      ),
    );
  }

  void _showTagExplanation(DecisionTag tag, bool isZh) {
    showDialog(
      context: context,
      builder: (ctx) {
        final l10n = AppLocalizations.of(ctx)!;
        return AlertDialog(
          title: Row(
            children: [
              Text(tag.icon, style: const TextStyle(fontSize: 32)),
              const SizedBox(width: 12),
              Expanded(child: Text(tag.getName(isZh))),
            ],
          ),
          content: Text(tag.getDescription(isZh)),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: Text(l10n.gotIt),
            ),
          ],
        );
      },
    );
  }

  Widget _buildTodayCaloriesCard() {
    final l10n = AppLocalizations.of(context)!;
    // 安全地转换数值类型
    final tdee = (_todayCalories!['tdee'] is int)
        ? _todayCalories!['tdee'] as int
        : (_todayCalories!['tdee'] as num?)?.toInt();
    final targetCalories = (_todayCalories!['target_calories'] is int)
        ? _todayCalories!['target_calories'] as int
        : (_todayCalories!['target_calories'] as num?)?.toInt();
    final consumedCalories = (_todayCalories!['consumed_calories'] is int)
        ? _todayCalories!['consumed_calories'] as int
        : (_todayCalories!['consumed_calories'] as num?)?.toInt();
    final remainingCalories = (_todayCalories!['remaining_calories'] is int)
        ? _todayCalories!['remaining_calories'] as int
        : (_todayCalories!['remaining_calories'] as num?)?.toInt();
    final date = _todayCalories!['date'] as String?;

    final target = targetCalories ?? tdee ?? 2000;
    final consumed = consumedCalories ?? 0;
    final remaining = remainingCalories ?? (target - consumed);
    final percentage = target > 0 ? ((consumed / target) * 100).toInt() : 0;

    final isOverTarget = consumed > target;

    return _elevatedCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFF3E0),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: const Icon(Icons.local_fire_department,
                        color: Color(0xFFFF6B35), size: 20),
                  ),
                  const SizedBox(width: 10),
                  Text(
                    l10n.todayCalories,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              GestureDetector(
                onTap: _loadTodayCalories,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.refresh_rounded, size: 15, color: _accentBlue),
                    const SizedBox(width: 4),
                    Text(
                      l10n.refresh,
                      style: TextStyle(
                        fontSize: 13,
                        color: _accentBlue,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _buildCalorieMetric(
                label: l10n.target,
                value: '$target',
                unit: 'kcal',
                color: const Color(0xFF3478F6),
              ),
              Container(
                height: 36,
                width: 1,
                color: const Color(0xFFE0E4EC),
              ),
              _buildCalorieMetric(
                label: l10n.consumed,
                value: '$consumed',
                unit: 'kcal',
                color: isOverTarget ? Colors.red : const Color(0xFF34C759),
              ),
              Container(
                height: 36,
                width: 1,
                color: const Color(0xFFE0E4EC),
              ),
              _buildCalorieMetric(
                label: l10n.remaining,
                value: remaining >= 0 ? '$remaining' : '${remaining.abs()}',
                unit: 'kcal',
                color: isOverTarget ? Colors.red : const Color(0xFFFF9500),
                prefix: isOverTarget ? l10n.overTarget : '',
              ),
            ],
          ),
          const SizedBox(height: 18),
          Container(
            height: 10,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(5),
              color: const Color(0xFFE8ECF2),
            ),
            child: FractionallySizedBox(
              alignment: Alignment.centerLeft,
              widthFactor: (percentage / 100).clamp(0.0, 1.0),
              child: Container(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(5),
                  gradient: LinearGradient(
                    colors: isOverTarget
                        ? [Colors.red.shade400, Colors.red.shade600]
                        : [const Color(0xFF6B8EF5), const Color(0xFF8B5CF6)],
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            isOverTarget
                ? l10n.overTargetPercent(percentage - 100)
                : l10n.completedPercent(percentage),
            style: TextStyle(
              fontSize: 12,
              color: isOverTarget ? Colors.red : const Color(0xFF8E99A8),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCalorieMetric({
    required String label,
    required String value,
    required String unit,
    required Color color,
    String prefix = '',
  }) {
    return Column(
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 13,
            color: Color(0xFF8E99A8),
            fontWeight: FontWeight.w500,
          ),
        ),
        const SizedBox(height: 6),
        Row(
          crossAxisAlignment: CrossAxisAlignment.baseline,
          textBaseline: TextBaseline.alphabetic,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (prefix.isNotEmpty) ...[
              Text(
                prefix,
                style: TextStyle(
                  fontSize: 12,
                  color: color,
                  fontWeight: FontWeight.w500,
                ),
              ),
              const SizedBox(width: 2),
            ],
            Text(
              value,
              style: TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
                color: color,
              ),
            ),
            const SizedBox(width: 3),
            Text(
              unit,
              style: const TextStyle(
                fontSize: 12,
                color: Color(0xFF8E99A8),
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildRecommendationReason() {
    final l10n = AppLocalizations.of(context)!;
    final reason = _result!['recommendation_reason'] as String?;
    if (reason == null || reason.isEmpty) return const SizedBox.shrink();

    return _elevatedCard(
      margin: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.lightbulb_outline, color: Colors.orange),
              const SizedBox(width: 8),
              Text(
                l10n.recommendationReason,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: _primaryText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            reason,
            style: const TextStyle(
              fontSize: 14,
              color: _secondaryText,
              height: 1.5,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildBudgetSummary() {
    final l10n = AppLocalizations.of(context)!;
    final summary = _result!['budget_summary'] as Map<String, dynamic>?;
    if (summary == null) return const SizedBox.shrink();

    // 安全地转换数值类型
    final budget = (summary['budget'] is int)
        ? summary['budget'] as int
        : (summary['budget'] as num?)?.toInt();
    final estimatedCost = (summary['estimated_cost'] is int)
        ? summary['estimated_cost'] as int
        : (summary['estimated_cost'] as num?)?.toInt();
    final remaining = (summary['remaining'] is int)
        ? summary['remaining'] as int
        : (summary['remaining'] as num?)?.toInt();
    final withinBudget = summary['within_budget'] as bool? ?? true;
    final message = summary['message'] as String?;

    return _elevatedCard(
      margin: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                withinBudget ? Icons.check_circle : Icons.warning,
                color: withinBudget ? Colors.green : Colors.red,
              ),
              const SizedBox(width: 8),
              Text(
                l10n.budgetAnalysis,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: _primaryText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.budget,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    '¥$budget',
                    style: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.estimatedCost,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    '¥$estimatedCost',
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                      color: withinBudget ? Colors.green : Colors.red,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.remainingOrOver,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    remaining != null && remaining >= 0
                        ? '¥$remaining'
                        : '¥${remaining?.abs()}',
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                      color: withinBudget ? Colors.green : Colors.red,
                    ),
                  ),
                ],
              ),
            ],
          ),
          if (message != null) ...[
            const SizedBox(height: 8),
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: withinBudget
                    ? Colors.green.withValues(alpha: 0.1)
                    : Colors.red.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                message,
                style: TextStyle(
                  color: withinBudget
                      ? Colors.green.shade700
                      : Colors.red.shade700,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildCalorieSummary() {
    final l10n = AppLocalizations.of(context)!;
    final summary = _result!['calorie_summary'] as Map<String, dynamic>?;
    if (summary == null) return const SizedBox.shrink();

    // 安全地转换数值类型
    final target = (summary['target'] is int)
        ? summary['target'] as int
        : (summary['target'] as num?)?.toInt();
    final estimatedTotal = (summary['estimated_total'] is int)
        ? summary['estimated_total'] as int
        : (summary['estimated_total'] as num?)?.toInt();
    final remaining = (summary['remaining'] is int)
        ? summary['remaining'] as int
        : (summary['remaining'] as num?)?.toInt();
    final withinTarget = summary['within_target'] as bool? ?? true;
    final percentage = (summary['percentage'] is int)
        ? summary['percentage'] as int
        : ((summary['percentage'] as num?)?.toInt() ?? 0);
    // 安全地转换 items 为 List
    final List<dynamic> items =
        (summary['items'] is List) ? summary['items'] as List : [];

    return _elevatedCard(
      margin: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                Icons.local_fire_department,
                color: withinTarget ? Colors.blue : Colors.orange,
              ),
              const SizedBox(width: 8),
              Text(
                l10n.calorieAnalysis,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: _primaryText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.target,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    '$target kcal',
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.estimatedIntake,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    '$estimatedTotal kcal',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: withinTarget ? Colors.blue : Colors.orange,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.remaining,
                      style: const TextStyle(color: _secondaryText)),
                  Text(
                    remaining != null && remaining >= 0
                        ? '$remaining kcal'
                        : '${remaining?.abs()} kcal',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: withinTarget ? Colors.green : Colors.red,
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 14),
          Container(
            height: 10,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(5),
              color: const Color(0xFFE8ECF2),
            ),
            child: FractionallySizedBox(
              alignment: Alignment.centerLeft,
              widthFactor: (percentage / 100).clamp(0.0, 1.0),
              child: Container(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(5),
                  gradient: LinearGradient(
                    colors: withinTarget
                        ? [const Color(0xFF6B8EF5), const Color(0xFF8B5CF6)]
                        : [const Color(0xFFFF9500), const Color(0xFFFF6B00)],
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            l10n.reachedTargetPercent(percentage),
            style: const TextStyle(
              fontSize: 12,
              color: Color(0xFF8E99A8),
            ),
          ),
          if (items.isNotEmpty) ...[
            const SizedBox(height: 12),
            const Divider(),
            const SizedBox(height: 8),
            Text(
              l10n.dishCalorieDetail,
              style: const TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.bold,
                color: _primaryText,
              ),
            ),
            const SizedBox(height: 8),
            ...items.map((item) {
              final itemMap = item as Map<String, dynamic>? ?? {};
              final name = itemMap['name']?.toString() ?? '';

              int? calories;
              final caloriesValue = itemMap['calories'];
              if (caloriesValue is num) {
                calories = caloriesValue.toInt();
              } else if (caloriesValue is String) {
                calories = int.tryParse(caloriesValue);
              }

              int? caloriesPer100g;
              final caloricsPer100gValue = itemMap['calories_per_100g'];
              if (caloricsPer100gValue is num) {
                caloriesPer100g = caloricsPer100gValue.toInt();
              } else if (caloricsPer100gValue is String) {
                caloriesPer100g = int.tryParse(caloricsPer100gValue);
              }

              return Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Expanded(child: Text(name)),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        Text(
                          '${calories ?? 0} kcal',
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                        if (caloriesPer100g != null)
                          Text(
                            '$caloriesPer100g kcal/100g',
                            style: TextStyle(
                              fontSize: 11,
                              color: Colors.grey.shade600,
                            ),
                          ),
                      ],
                    ),
                  ],
                ),
              );
            }),
          ],
        ],
      ),
    );
  }
}

class _DashedBorderPainter extends CustomPainter {
  final Color color;
  final double radius;
  final double strokeWidth;
  final double dashWidth;
  final double dashSpace;

  _DashedBorderPainter({
    required this.color,
    required this.radius,
    this.strokeWidth = 1.5,
    this.dashWidth = 6,
    this.dashSpace = 4,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = strokeWidth
      ..style = PaintingStyle.stroke;

    final path = Path()
      ..addRRect(RRect.fromRectAndRadius(
        Offset.zero & size,
        Radius.circular(radius),
      ));

    final dashPath = Path();
    for (final metric in path.computeMetrics()) {
      double distance = 0;
      while (distance < metric.length) {
        final end = (distance + dashWidth).clamp(0, metric.length).toDouble();
        dashPath.addPath(metric.extractPath(distance, end), Offset.zero);
        distance += dashWidth + dashSpace;
      }
    }
    canvas.drawPath(dashPath, paint);
  }

  @override
  bool shouldRepaint(covariant _DashedBorderPainter oldDelegate) =>
      color != oldDelegate.color ||
      radius != oldDelegate.radius ||
      strokeWidth != oldDelegate.strokeWidth;
}
