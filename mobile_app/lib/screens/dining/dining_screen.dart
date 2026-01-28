import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';

import '../../services/api_service.dart';
import '../../providers/token_provider.dart';
import '../../providers/learning_mode_provider.dart';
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
  File? _imageFile;
  bool _isAnalyzing = false;
  Map<String, dynamic>? _result;
  LearningInsights? _learningInsights;
  
  // 使用英文作为内部值，这样不受语言切换影响
  final List<String> _tagKeys = [
    'lowoilsalt',
    'sugarcontrol',
    'lowfat',
    'highprotein',
    'vegetarian',
  ];
  final Set<String> _selectedTags = {};
  
  // 新增：推荐模式
  String _recommendationMode = 'balanced'; // explorer/recommended/balanced
  
  // 新增：当天状态
  final Set<String> _dailyStatus = {};
  final List<String> _availableStatus = [
    '生病', '训练日', '聚餐', '熬夜', '考试', '工作繁忙'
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
    final l10n = AppLocalizations.of(context)!;
    if (_imageFile == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.selectMenuImage)),
      );
      return;
    }
    
    setState(() {
      _isAnalyzing = true;
    });
    
    try {
      // 读取图片并转换为 Base64
      final bytes = await _imageFile!.readAsBytes();
      final base64Image = base64Encode(bytes);
      
      // 解析预算和卡路里
      int? budget;
      int? targetCals;
      
      if (_budgetController.text.trim().isNotEmpty) {
        budget = int.tryParse(_budgetController.text.trim());
      }
      
      if (_caloriesController.text.trim().isNotEmpty) {
        targetCals = int.tryParse(_caloriesController.text.trim());
      }
      
      // 调用 API
      final apiService = ApiService();
      final learningMode = context.read<LearningModeProvider>().isLearningMode;
      
      final result = await apiService.recognizeMenu(
        imageBase64: base64Image,
        userTags: _selectedTags.isNotEmpty ? _selectedTags.toList() : null,
        learningMode: learningMode,
        recommendationMode: _recommendationMode,
        dailyStatus: _dailyStatus.isNotEmpty ? _dailyStatus.toList() : null,
        mealBudget: budget,
        targetCalories: targetCals,
      );
      
      if (result != null && result['success'] == true) {
        setState(() {
          _result = result;
          // 解析学习模式数据
          if (result['learning_insights'] != null) {
            _learningInsights = LearningInsights.fromJson(
              result['learning_insights']
            );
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
      setState(() {
        _isAnalyzing = false;
      });
    }
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.intelligentDining),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
        actions: [
          _buildLearningModeToggle(),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // 今日卡路里状态卡片
            if (_todayCalories != null) _buildTodayCaloriesCard(),
            if (_todayCalories != null) const SizedBox(height: 16),
            
            // 功能说明
            Container(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    Colors.orange.withOpacity(0.15),
                    Colors.orange.withOpacity(0.05),
                  ],
                ),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(
                  color: Colors.orange.withOpacity(0.3),
                  width: 1.5,
                ),
              ),
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: Colors.orange.withOpacity(0.2),
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.restaurant_menu,
                      size: 48,
                      color: Colors.orange,
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    l10n.scanMenu,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    l10n.scanMenuDesc,
                    style: TextStyle(
                      color: Colors.grey.shade600,
                      fontSize: 14,
                    ),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            
            // 健康标签选择
            Text(
              l10n.selectHealthPreferences,
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: _tagKeys.map((key) {
                final isSelected = _selectedTags.contains(key);
                return FilterChip(
                  label: Text(_getHealthTagLabel(l10n, key)),
                  selected: isSelected,
                  onSelected: (selected) {
                    setState(() {
                      if (selected) {
                        _selectedTags.add(key);
                      } else {
                        _selectedTags.remove(key);
                      }
                    });
                  },
                );
              }).toList(),
            ),
            const SizedBox(height: 20),
            
            // 推荐模式选择
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.restaurant_menu, size: 20),
                        SizedBox(width: 8),
                        Text(
                          '推荐模式',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 15,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: _buildRecommendationModeChip(
                            icon: '🔍',
                            label: '尝鲜模式',
                            subtitle: '特色创新',
                            value: 'explorer',
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: _buildRecommendationModeChip(
                            icon: '👤',
                            label: '推荐模式',
                            subtitle: '基于偏好',
                            value: 'recommended',
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: _buildRecommendationModeChip(
                            icon: '⚖️',
                            label: '平衡模式',
                            subtitle: '推荐',
                            value: 'balanced',
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            
            // 当天状态选择
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.today, size: 20),
                        SizedBox(width: 8),
                        Text(
                          '今天的状态（选填）',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 15,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: _availableStatus.map((status) {
                        final isSelected = _dailyStatus.contains(status);
                        return FilterChip(
                          label: Text(status),
                          selected: isSelected,
                          onSelected: (selected) {
                            setState(() {
                              if (selected) {
                                _dailyStatus.add(status);
                              } else {
                                _dailyStatus.remove(status);
                              }
                            });
                          },
                          selectedColor: Colors.blue.withOpacity(0.2),
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            
            // 预算和卡路里输入
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.track_changes, size: 20),
                        SizedBox(width: 8),
                        Text(
                          '预算和热量管理（选填）',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 15,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _budgetController,
                            keyboardType: TextInputType.number,
                            decoration: const InputDecoration(
                              labelText: '本餐预算（元）',
                              prefixIcon: Icon(Icons.attach_money),
                              border: OutlineInputBorder(),
                              isDense: true,
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: TextField(
                            controller: _caloriesController,
                            keyboardType: TextInputType.number,
                            decoration: const InputDecoration(
                              labelText: '目标卡路里',
                              prefixIcon: Icon(Icons.local_fire_department),
                              border: OutlineInputBorder(),
                              isDense: true,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            
            // 图片选择按钮
            if (_imageFile == null) ...[
              SizedBox(
                width: double.infinity,
                height: 56,
                child: ElevatedButton.icon(
                  onPressed: () => _pickImage(ImageSource.camera),
                  icon: const Icon(Icons.camera_alt),
                  label: Text(
                    l10n.captureMenu,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.orange,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                height: 56,
                child: OutlinedButton.icon(
                  onPressed: () => _pickImage(ImageSource.gallery),
                  icon: const Icon(Icons.photo_library),
                  label: Text(
                    l10n.chooseFromGalleryMenu,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.orange,
                    side: const BorderSide(color: Colors.orange, width: 2),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
            ],
            
            // 显示选中的图片
            if (_imageFile != null) ...[
              Card(
                child: Column(
                  children: [
                    ClipRRect(
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(12),
                      ),
                      child: Image.file(
                        _imageFile!,
                        fit: BoxFit.cover,
                      ),
                    ),
                    Padding(
                      padding: const EdgeInsets.all(8),
                      child: Row(
                        children: [
                          Expanded(
                            child: ElevatedButton(
                              onPressed: _isAnalyzing ? null : _analyzeMenu,
                              child: _isAnalyzing
                                  ? const SizedBox(
                                      height: 20,
                                      width: 20,
                                      child: CircularProgressIndicator(strokeWidth: 2),
                                    )
                                  : Text(l10n.startAnalysis),
                            ),
                          ),
                          const SizedBox(width: 8),
                          IconButton(
                            onPressed: () {
                              setState(() {
                                _imageFile = null;
                                _result = null;
                              });
                            },
                            icon: const Icon(Icons.close),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ],
            
            // 显示分析结果
            if (_result != null) ...[
              const SizedBox(height: 24),
              
              // 推荐原因（如果有）
              if (_result!['recommendation_reason'] != null)
                _buildRecommendationReason(),
              
              // 预算摘要（如果有）
              if (_result!['budget_summary'] != null)
                _buildBudgetSummary(),
              
              // 卡路里摘要（如果有）
              if (_result!['calorie_summary'] != null)
                _buildCalorieSummary(),
              
              // 学习模式洞察（如果有）
              if (_learningInsights != null)
                _buildDiningLearningInsights(),
              
              _buildResultSection(),
            ],
          ],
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
          Card(
            color: Colors.red.shade50,
            child: Padding(
              padding: const EdgeInsets.all(16),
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
                        final allergensList = (warningMap['allergens'] as List?)?.map((e) => e.toString()).toList() ?? [];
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
          ...recommendations.map((dish) => _buildDishCard(dish, isRecommended: true)),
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
      ],
    );
  }
  
  Widget _buildDishCard(Map<String, dynamic> dish, {bool isRecommended = false}) {
    final l10n = AppLocalizations.of(context)!;
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    dish['name'] ?? l10n.unknownDish,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),
                if (isRecommended)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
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
            if (dish['estimated_calories'] != null) ...[
              const SizedBox(height: 4),
              Text(
                l10n.calories(dish['estimated_calories'].toString()),
                style: TextStyle(color: Colors.grey.shade600),
              ),
            ],
            if (dish['tags'] != null && dish['tags'] is List && (dish['tags'] as List).isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 4,
                runSpacing: 4,
                children: (dish['tags'] as List).map((tag) => Chip(
                      label: Text(
                        tag.toString(),
                        style: const TextStyle(fontSize: 12),
                      ),
                      materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      padding: EdgeInsets.zero,
                    )).toList(),
              ),
            ],
          ],
        ),
      ),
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
        
        String message = '';
        switch (value) {
          case 'explorer':
            message = '已选择尝鲜模式：将推荐特色创新菜品';
            break;
          case 'recommended':
            message = '已选择推荐模式：将严格根据您的偏好推荐';
            break;
          case 'balanced':
            message = '已选择平衡模式：综合考虑口味和营养';
            break;
        }
        
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(message),
            duration: const Duration(seconds: 2),
          ),
        );
      },
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
        decoration: BoxDecoration(
          color: isSelected ? Colors.orange.withOpacity(0.1) : Colors.grey.withOpacity(0.05),
          border: Border.all(
            color: isSelected ? Colors.orange : Colors.grey.withOpacity(0.3),
            width: isSelected ? 2 : 1,
          ),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Column(
          children: [
            Text(
              icon,
              style: const TextStyle(fontSize: 24),
            ),
            const SizedBox(height: 4),
            Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: isSelected ? FontWeight.bold : FontWeight.normal,
                color: isSelected ? Colors.orange : Colors.black87,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 2),
            Text(
              subtitle,
              style: TextStyle(
                fontSize: 11,
                color: isSelected ? Colors.orange : Colors.grey.shade600,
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
        return Padding(
          padding: const EdgeInsets.only(right: 8),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                provider.isLearningMode ? Icons.school : Icons.psychology_outlined,
                size: 20,
                color: provider.isLearningMode ? Colors.amber : Colors.grey,
              ),
              const SizedBox(width: 4),
              Switch(
                value: provider.isLearningMode,
                onChanged: (_) {
                  provider.toggleMode();
                  final message = provider.isLearningMode 
                      ? '学习模式已开启' 
                      : '普通模式';
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(
                      content: Text(message),
                      duration: const Duration(seconds: 1),
                    ),
                  );
                },
                activeColor: Colors.amber,
              ),
            ],
          ),
        );
      },
    );
  }
  
  Widget _buildDiningLearningInsights() {
    if (_learningInsights == null) return const SizedBox.shrink();
    
    final isZh = Localizations.localeOf(context).languageCode == 'zh';
    
    return Column(
      children: [
        Card(
          margin: const EdgeInsets.only(bottom: 16),
          elevation: 3,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.lightbulb, color: Colors.amber, size: 24),
                    const SizedBox(width: 8),
                    Text(
                      isZh ? '分析洞察' : 'Analysis Insights',
                      style: Theme.of(context).textTheme.titleLarge,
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
                        avatar: Text(tag.icon, style: const TextStyle(fontSize: 16)),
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
                    isZh ? '关键考虑因素' : 'Key Factors',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  ..._learningInsights!.keyFactors.entries.map((entry) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.check_circle, size: 16, color: Colors.green),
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
        ),
        
        // 推理步骤面板
        _buildDiningReasoningPanel(isZh),
      ],
    );
  }
  
  Widget _buildDiningReasoningPanel(bool isZh) {
    if (_learningInsights == null) return const SizedBox.shrink();
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: ExpansionTile(
        leading: const Icon(Icons.psychology, color: Colors.orange),
        title: Text(isZh ? '查看分析思考过程' : 'View Analysis Process'),
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                ..._learningInsights!.reasoningSteps.asMap().entries.map((entry) {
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
                            style: const TextStyle(fontSize: 12, color: Colors.white),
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
                      const Icon(Icons.tips_and_updates, size: 20, color: Colors.green),
                      const SizedBox(width: 8),
                      Text(
                        isZh ? '健康建议' : 'Health Tips',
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
      builder: (context) => AlertDialog(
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
            onPressed: () => Navigator.pop(context),
            child: Text(isZh ? '知道了' : 'Got it'),
          ),
        ],
      ),
    );
  }
  
  Widget _buildTodayCaloriesCard() {
    final tdee = _todayCalories!['tdee'] as int?;
    final targetCalories = _todayCalories!['target_calories'] as int?;
    final consumedCalories = _todayCalories!['consumed_calories'] as int?;
    final remainingCalories = _todayCalories!['remaining_calories'] as int?;
    final date = _todayCalories!['date'] as String?;
    
    final target = targetCalories ?? tdee ?? 2000;
    final consumed = consumedCalories ?? 0;
    final remaining = remainingCalories ?? target;
    final percentage = ((consumed / target) * 100).clamp(0, 100).toInt();
    
    final isOverTarget = consumed > target;
    
    return Card(
      color: isOverTarget ? Colors.red.shade50 : Colors.blue.shade50,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Row(
                  children: [
                    Icon(Icons.local_fire_department, color: Colors.orange, size: 24),
                    SizedBox(width: 8),
                    Text(
                      '今日卡路里',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
                TextButton.icon(
                  onPressed: _loadTodayCalories,
                  icon: const Icon(Icons.refresh, size: 16),
                  label: const Text('刷新', style: TextStyle(fontSize: 12)),
                  style: TextButton.styleFrom(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                _buildCalorieMetric(
                  label: '目标',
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
                  label: '已摄入',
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
                  label: '剩余',
                  value: remaining >= 0 ? '$remaining' : '${remaining.abs()}',
                  unit: 'kcal',
                  color: isOverTarget ? Colors.red : Colors.orange,
                  prefix: isOverTarget ? '超出' : '',
                ),
              ],
            ),
            
            const SizedBox(height: 16),
            LinearProgressIndicator(
              value: percentage / 100,
              backgroundColor: Colors.grey.shade300,
              color: isOverTarget ? Colors.red : Colors.blue,
              minHeight: 8,
            ),
            const SizedBox(height: 8),
            Text(
              isOverTarget 
                  ? '已超出目标 ${percentage - 100}%'
                  : '已完成 $percentage%',
              style: TextStyle(
                fontSize: 12,
                color: isOverTarget ? Colors.red : Colors.grey.shade600,
              ),
            ),
          ],
        ),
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
    final reason = _result!['recommendation_reason'] as String?;
    if (reason == null || reason.isEmpty) return const SizedBox.shrink();
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Row(
              children: [
                Icon(Icons.lightbulb_outline, color: Colors.orange),
                SizedBox(width: 8),
                Text(
                  '推荐说明',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              reason,
              style: TextStyle(
                fontSize: 14,
                color: Colors.grey.shade700,
                height: 1.5,
              ),
            ),
          ],
        ),
      ),
    );
  }
  
  Widget _buildBudgetSummary() {
    final summary = _result!['budget_summary'] as Map<String, dynamic>?;
    if (summary == null) return const SizedBox.shrink();
    
    final budget = summary['budget'] as int?;
    final estimatedCost = summary['estimated_cost'] as int?;
    final remaining = summary['remaining'] as int?;
    final withinBudget = summary['within_budget'] as bool? ?? true;
    final message = summary['message'] as String?;
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      color: withinBudget ? Colors.green.shade50 : Colors.red.shade50,
      child: Padding(
        padding: const EdgeInsets.all(16),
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
                const Text(
                  '预算分析',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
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
                    Text('预算', style: TextStyle(color: Colors.grey.shade600)),
                    Text(
                      '¥$budget',
                      style: const TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('预计花费', style: TextStyle(color: Colors.grey.shade600)),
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
                    Text('剩余/超出', style: TextStyle(color: Colors.grey.shade600)),
                    Text(
                      remaining != null && remaining >= 0 ? '¥$remaining' : '¥${remaining?.abs()}',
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
                      ? Colors.green.withOpacity(0.1) 
                      : Colors.red.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  message,
                  style: TextStyle(
                    color: withinBudget ? Colors.green.shade700 : Colors.red.shade700,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
  
  Widget _buildCalorieSummary() {
    final summary = _result!['calorie_summary'] as Map<String, dynamic>?;
    if (summary == null) return const SizedBox.shrink();
    
    final target = summary['target'] as int?;
    final estimatedTotal = summary['estimated_total'] as int?;
    final remaining = summary['remaining'] as int?;
    final withinTarget = summary['within_target'] as bool? ?? true;
    final percentage = summary['percentage'] as int? ?? 0;
    // 安全地转换 items 为 List
    final List<dynamic> items = (summary['items'] is List) 
        ? summary['items'] as List 
        : [];
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      color: withinTarget ? Colors.blue.shade50 : Colors.orange.shade50,
      child: Padding(
        padding: const EdgeInsets.all(16),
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
                const Text(
                  '卡路里分析',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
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
                    Text('目标', style: TextStyle(color: Colors.grey.shade600)),
                    Text(
                      '$target kcal',
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ],
                ),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('预计摄入', style: TextStyle(color: Colors.grey.shade600)),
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
                    Text('剩余', style: TextStyle(color: Colors.grey.shade600)),
                    Text(
                      remaining != null && remaining >= 0 ? '$remaining kcal' : '${remaining?.abs()} kcal',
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
            LinearProgressIndicator(
              value: percentage / 100,
              backgroundColor: Colors.grey.shade200,
              color: withinTarget ? Colors.blue : Colors.orange,
              minHeight: 8,
            ),
            const SizedBox(height: 8),
            Text(
              '已达目标的 $percentage%',
              style: TextStyle(
                fontSize: 12,
                color: Colors.grey.shade600,
              ),
            ),
            if (items.isNotEmpty) ...[
              const SizedBox(height: 12),
              const Divider(),
              const SizedBox(height: 8),
              const Text(
                '菜品卡路里明细',
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 8),
              ...items.map((item) {
                final itemMap = item as Map<String, dynamic>? ?? {};
                final name = itemMap['name']?.toString() ?? '';
                
                // 安全地转换 calories 为 int
                int? calories;
                final caloriesValue = itemMap['calories'];
                if (caloriesValue is int) {
                  calories = caloriesValue;
                } else if (caloriesValue is double) {
                  calories = caloriesValue.toInt();
                } else if (caloriesValue is String) {
                  calories = int.tryParse(caloriesValue);
                }
                
                // 安全地转换 calories_per_100g 为 int
                int? caloriesPer100g;
                final caloricsPer100gValue = itemMap['calories_per_100g'];
                if (caloricsPer100gValue is int) {
                  caloriesPer100g = caloricsPer100gValue;
                } else if (caloricsPer100gValue is double) {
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
      ),
    );
  }
}


