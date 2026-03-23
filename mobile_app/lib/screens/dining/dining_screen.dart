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
import '../../l10n/app_localizations.dart';
import '../../models/learning_mode.dart';

/// 智能餐饮助手页面
class DiningScreen extends StatefulWidget {
  const DiningScreen({super.key});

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
  File? _imageFile;
  bool _isAnalyzing = false;
  Map<String, dynamic>? _result;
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
  final List<String> _availableStatus = ['生病', '训练日', '聚餐', '熬夜', '考试', '工作繁忙'];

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

  static const _primaryText = Color(0xFF1C1C1E);
  static const _secondaryText = Color(0xFF8E8E93);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildTopBar(context, l10n),
              const SizedBox(height: 16),

              if (_todayCalories != null) _buildTodayCaloriesCard(),
              if (_todayCalories != null) const SizedBox(height: 16),

              // 拍摄或上传菜单图片
              _elevatedCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 36, horizontal: 20),
                child: Column(
                  children: [
                    Container(
                      width: 80,
                      height: 80,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: const Color(0xFFF2F2F7),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.04),
                            blurRadius: 8,
                            offset: const Offset(0, 2),
                          ),
                        ],
                      ),
                      child: const Icon(Icons.add,
                          size: 36, color: _secondaryText),
                    ),
                    const SizedBox(height: 20),
                    Text(
                      l10n.scanMenu,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                        color: _primaryText,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      l10n.scanMenuDesc,
                      style:
                          const TextStyle(color: _secondaryText, fontSize: 14),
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
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(16),
                        color: const Color(0xFFF5F5FA),
                      ),
                      child: TextField(
                        controller: _healthPreferenceController,
                        decoration: InputDecoration(
                          hintText: l10n.preferencesHintShort,
                          hintStyle: TextStyle(
                              color: _secondaryText.withValues(alpha: 0.72)),
                          border: InputBorder.none,
                          contentPadding: const EdgeInsets.all(14),
                          prefixIcon: const Icon(Icons.favorite,
                              color: Colors.redAccent),
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _buildExampleChip(l10n.healthTagLowOilSalt,
                            _healthPreferenceController),
                        _buildExampleChip(l10n.healthTagSugarControl,
                            _healthPreferenceController),
                        _buildExampleChip(
                            l10n.healthTagLowFat, _healthPreferenceController),
                        _buildExampleChip(l10n.healthTagHighProtein,
                            _healthPreferenceController),
                        _buildExampleChip(l10n.healthTagVegetarian,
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
                            top: Radius.circular(24)),
                        child: Image.file(_imageFile!, fit: BoxFit.cover),
                      ),
                      Padding(
                        padding: const EdgeInsets.all(12),
                        child: Row(
                          children: [
                            Expanded(
                              child: _buildGradientActionButton(
                                onPressed: _isAnalyzing ? null : _analyzeMenu,
                                icon: Icons.analytics,
                                label: _isAnalyzing
                                    ? l10n.analyzing
                                    : l10n.startAnalysis,
                              ),
                            ),
                            const SizedBox(width: 8),
                            Container(
                              decoration: BoxDecoration(
                                color: const Color(0xFFF2F2F7),
                                borderRadius: BorderRadius.circular(16),
                              ),
                              child: IconButton(
                                onPressed: () {
                                  setState(() {
                                    _imageFile = null;
                                    _result = null;
                                  });
                                },
                                icon: const Icon(Icons.close,
                                    color: _secondaryText),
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

  Widget _buildTopBar(BuildContext context, AppLocalizations l10n) {
    return SizedBox(
      height: 48,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: GestureDetector(
              onTap: () => context.pop(),
              child: Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(24),
                  color: const Color(0xFFF2F2F7),
                  border: Border.all(color: const Color(0xFFE5E5EA)),
                ),
                child: const Icon(
                  Icons.arrow_back_ios_new_rounded,
                  color: Color(0xFF007AFF),
                  size: 20,
                ),
              ),
            ),
          ),
          Center(
            child: Text(
              l10n.intelligentDining,
              style: const TextStyle(
                color: _primaryText,
                fontSize: 20,
                fontWeight: FontWeight.w800,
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
    return Container(
      width: double.infinity,
      margin: margin,
      padding: padding ?? const EdgeInsets.all(20),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        color: color ?? Colors.white,
        border: Border.all(color: const Color(0xFFE8E8ED), width: 1.2),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: child,
    );
  }

  Widget _buildSectionHeader(String title, Color barColor) {
    return Row(
      children: [
        Container(
          width: 4,
          height: 20,
          decoration: BoxDecoration(
            color: barColor,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 10),
        Text(
          title,
          style: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
            color: _primaryText,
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
            final tmpController = TextEditingController(text: controller.text);
            return AlertDialog(
              title: Text(label),
              content: TextField(
                controller: tmpController,
                keyboardType: TextInputType.number,
                autofocus: true,
                decoration: InputDecoration(
                  hintText: '请输入数值',
                  border: const OutlineInputBorder(),
                  prefix: prefix.isNotEmpty ? Text(prefix) : null,
                  suffix: suffix.isNotEmpty ? Text(suffix) : null,
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx),
                  child: const Text('取消'),
                ),
                TextButton(
                  onPressed: () {
                    controller.text = tmpController.text;
                    Navigator.pop(ctx);
                    setState(() {});
                  },
                  child: const Text('确定'),
                ),
              ],
            );
          },
        );
      },
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          color: Colors.white,
          border: Border.all(color: const Color(0xFFE8E8ED), width: 1.2),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.05),
              blurRadius: 12,
              offset: const Offset(0, 4),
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
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: iconColor, size: 20),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label,
                      style:
                          const TextStyle(fontSize: 12, color: _secondaryText)),
                  const SizedBox(height: 2),
                  Text(
                    controller.text.isEmpty
                        ? '$prefix--$suffix'
                        : '$prefix${controller.text}$suffix',
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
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
      return SizedBox(
        width: double.infinity,
        height: 56,
        child: OutlinedButton.icon(
          onPressed: onPressed,
          icon: Icon(icon),
          label: Text(label,
              style:
                  const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
          style: OutlinedButton.styleFrom(
            foregroundColor: Colors.orange,
            side: const BorderSide(color: Colors.orange, width: 1.5),
            shape:
                RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          ),
        ),
      );
    }
    return Container(
      width: double.infinity,
      height: 56,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: const LinearGradient(
          colors: [Color(0xFFFF9800), Color(0xFFFFB74D)],
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.orange.withValues(alpha: 0.3),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          onTap: onPressed,
          borderRadius: BorderRadius.circular(20),
          child: Center(
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(icon, color: Colors.white, size: 22),
                const SizedBox(width: 8),
                Text(
                  label,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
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
                      '• ${warningMap['dish_name']}: 含 ${allergensList.join('、')}',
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
          Text(
            l10n.recommendedForYou,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 8),
          ...recommendations
              .map((dish) => _buildDishCard(dish, isRecommended: true)),
          const SizedBox(height: 16),
        ],

        // 所有菜品
        Text(
          l10n.identifiedDishes,
          style: const TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 8),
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
                    '${_selectedDishes.length} 道菜',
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
                        ' 卡',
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
          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: _isAddingToCalories ? null : _addToTodayCalories,
              icon: _isAddingToCalories
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(
                          strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.add_circle, color: Colors.white),
              label: Text(
                _isAddingToCalories ? l10n.adding : l10n.addToTodayCalories,
                style: const TextStyle(color: Colors.white),
              ),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.orange,
                elevation: 0,
                padding: const EdgeInsets.symmetric(vertical: 12),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16),
                ),
              ),
            ),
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

    return GestureDetector(
      onTap: () {
        setState(() {
          if (isSelected) {
            _selectedDishes.remove(dishName);
          } else {
            _selectedDishes.add(dishName);
          }
        });
      },
      child: Container(
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          color: isSelected ? const Color(0xFFF0FFF4) : Colors.white,
          border: Border.all(
            color:
                isSelected ? const Color(0xFF34C759) : const Color(0xFFE8E8ED),
            width: isSelected ? 1.5 : 1.2,
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.05),
              blurRadius: 12,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                // 选择框
                Checkbox(
                  value: isSelected,
                  onChanged: (selected) {
                    setState(() {
                      if (selected == true) {
                        _selectedDishes.add(dishName);
                      } else {
                        _selectedDishes.remove(dishName);
                      }
                    });
                  },
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        dishName,
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      if (calories != null) ...[
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            Icon(Icons.local_fire_department,
                                size: 16, color: Colors.orange.shade700),
                            const SizedBox(width: 4),
                            Text(
                              '${calories.toString()} 卡路里',
                              style: TextStyle(
                                color: Colors.orange.shade700,
                                fontWeight: FontWeight.w500,
                                fontSize: 14,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ],
                  ),
                ),
                if (isRecommended)
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.green,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(
                      l10n.recommended,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 12,
                      ),
                    ),
                  ),
              ],
            ),
            if (dish['tags'] != null &&
                dish['tags'] is List &&
                (dish['tags'] as List).isNotEmpty) ...[
              const SizedBox(height: 8),
              Padding(
                padding: const EdgeInsets.only(left: 48),
                child: Wrap(
                  spacing: 4,
                  runSpacing: 4,
                  children: (dish['tags'] as List)
                      .map((tag) => Chip(
                            label: Text(
                              tag.toString(),
                              style: const TextStyle(
                                  fontSize: 12, color: Colors.black87),
                            ),
                            materialTapTargetSize:
                                MaterialTapTargetSize.shrinkWrap,
                            padding: EdgeInsets.zero,
                          ))
                      .toList(),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }

  /// 构建示例芯片
  Widget _buildExampleChip(String text, TextEditingController controller) {
    return ActionChip(
      label: Text(
        text,
        style: const TextStyle(fontSize: 12, color: Colors.black87),
      ),
      onPressed: () {
        final currentText = controller.text.trim();
        if (currentText.isEmpty) {
          controller.text = text;
        } else if (!currentText.contains(text)) {
          controller.text = '$currentText、$text';
        }
      },
      backgroundColor: Colors.grey.shade100,
      side: BorderSide(color: Colors.grey.shade300),
    );
  }

  Widget _buildRecommendationModeChip({
    required String icon,
    required String label,
    required String subtitle,
    required String value,
  }) {
    final isSelected = _recommendationMode == value;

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
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
        decoration: BoxDecoration(
          color: isSelected ? const Color(0xFFFFF8E1) : const Color(0xFFF8F8FC),
          border: Border.all(
            color: isSelected ? Colors.orange : const Color(0xFFE8E8ED),
            width: isSelected ? 2 : 1,
          ),
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          children: [
            Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                color: isSelected
                    ? const Color(0xFFFFF3E0)
                    : const Color(0xFFF0F0F5),
                borderRadius: BorderRadius.circular(14),
              ),
              alignment: Alignment.center,
              child: Text(icon, style: const TextStyle(fontSize: 22)),
            ),
            const SizedBox(height: 8),
            Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                color: isSelected ? Colors.orange.shade800 : _primaryText,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 2),
            Text(
              subtitle,
              style: TextStyle(
                fontSize: 11,
                color: isSelected ? Colors.orange : _secondaryText,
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
        return Padding(
          padding: const EdgeInsets.only(right: 8),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                provider.isLearningMode
                    ? Icons.school
                    : Icons.psychology_outlined,
                size: 20,
                color: provider.isLearningMode ? Colors.amber : Colors.grey,
              ),
              const SizedBox(width: 4),
              Switch(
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
                activeThumbColor: Colors.amber,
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
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        color: Colors.white,
        border: Border.all(color: const Color(0xFFE8E8ED), width: 1.2),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      clipBehavior: Clip.antiAlias,
      child: ExpansionTile(
        leading: const Icon(Icons.psychology, color: Colors.orange),
        title: Text(l10n.viewAnalysisProcess),
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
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
                        CircleAvatar(
                          radius: 12,
                          backgroundColor: Colors.orange,
                          child: Text(
                            '$stepNumber',
                            style: const TextStyle(
                                fontSize: 12, color: Colors.white),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            stepText,
                            style: const TextStyle(fontSize: 14, height: 1.5),
                          ),
                        ),
                      ],
                    ),
                  );
                }),

                // 健康建议
                if (_learningInsights!.alternatives.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const Divider(),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      const Icon(Icons.tips_and_updates,
                          size: 20, color: Colors.green),
                      const SizedBox(width: 8),
                      Text(
                        l10n.healthTips,
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  ..._learningInsights!.alternatives.map((tip) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('• '),
                          Expanded(child: Text(tip)),
                        ],
                      ),
                    );
                  }),
                ],
              ],
            ),
          ),
        ],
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
    final remaining = remainingCalories ?? target;
    final percentage = ((consumed / target) * 100).clamp(0, 100).toInt();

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
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFF3E0),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.local_fire_department,
                        color: Colors.orange, size: 20),
                  ),
                  const SizedBox(width: 10),
                  Text(
                    l10n.todayCalories,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: _primaryText,
                    ),
                  ),
                ],
              ),
              TextButton.icon(
                onPressed: _loadTodayCalories,
                icon: const Icon(Icons.refresh, size: 16),
                label: Text(l10n.refresh, style: const TextStyle(fontSize: 12)),
                style: TextButton.styleFrom(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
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
                color: Colors.blue,
              ),
              Container(
                height: 40,
                width: 1,
                color: Colors.grey.shade300,
              ),
              _buildCalorieMetric(
                label: l10n.consumed,
                value: '$consumed',
                unit: 'kcal',
                color: isOverTarget ? Colors.red : Colors.green,
              ),
              Container(
                height: 40,
                width: 1,
                color: Colors.grey.shade300,
              ),
              _buildCalorieMetric(
                label: l10n.remaining,
                value: remaining >= 0 ? '$remaining' : '${remaining.abs()}',
                unit: 'kcal',
                color: isOverTarget ? Colors.red : Colors.orange,
                prefix: isOverTarget ? l10n.overTarget : '',
              ),
            ],
          ),
          const SizedBox(height: 16),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: percentage / 100,
              backgroundColor: Colors.grey.shade300,
              color: isOverTarget ? Colors.red : Colors.blue,
              minHeight: 8,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            isOverTarget
                ? l10n.overTargetPercent(percentage - 100)
                : l10n.completedPercent(percentage),
            style: TextStyle(
              fontSize: 12,
              color: isOverTarget ? Colors.red : Colors.grey.shade600,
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
          style: TextStyle(
            fontSize: 12,
            color: Colors.grey.shade600,
          ),
        ),
        const SizedBox(height: 4),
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
                fontSize: 20,
                fontWeight: FontWeight.bold,
                color: color,
              ),
            ),
            const SizedBox(width: 2),
            Text(
              unit,
              style: TextStyle(
                fontSize: 11,
                color: Colors.grey.shade600,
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
          const SizedBox(height: 12),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: percentage / 100,
              backgroundColor: Colors.grey.shade200,
              color: withinTarget ? Colors.blue : Colors.orange,
              minHeight: 8,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            l10n.reachedTargetPercent(percentage),
            style: const TextStyle(
              fontSize: 12,
              color: _secondaryText,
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
