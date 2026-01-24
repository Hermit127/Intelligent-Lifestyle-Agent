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
      
      // 调用 API
      final apiService = ApiService();
      final learningMode = context.read<LearningModeProvider>().isLearningMode;
      
      final result = await apiService.recognizeMenu(
        imageBase64: base64Image,
        userTags: _selectedTags.isNotEmpty ? _selectedTags.toList() : null,
        learningMode: learningMode,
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
                      color: Colors.grey[600],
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
            color: Colors.red[50],
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.warning, color: Colors.red[700]),
                      const SizedBox(width: 8),
                      Text(
                        l10n.allergyWarnings,
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: Colors.red[700],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  ...warnings.map((warning) => Padding(
                        padding: const EdgeInsets.only(bottom: 4),
                        child: Text(
                          '• ${warning['dish_name']}: 含 ${warning['allergens'].join('、')}',
                          style: TextStyle(color: Colors.red[700]),
                        ),
                      )),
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
                style: TextStyle(color: Colors.grey[600]),
              ),
            ],
            if (dish['tags'] != null && (dish['tags'] as List).isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 4,
                runSpacing: 4,
                children: (dish['tags'] as List).map((tag) => Chip(
                      label: Text(
                        tag,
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
                      final tag = TagLibrary.tags[tagKey];
                      if (tag == null) return const SizedBox.shrink();
                      
                      return ActionChip(
                        avatar: Text(tag.icon, style: const TextStyle(fontSize: 16)),
                        label: Text(tag.getName(isZh)),
                        onPressed: () => _showTagExplanation(tag, isZh),
                        backgroundColor: Colors.orange[50],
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
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        CircleAvatar(
                          radius: 12,
                          backgroundColor: Colors.orange,
                          child: Text(
                            '${entry.key + 1}',
                            style: const TextStyle(fontSize: 12, color: Colors.white),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            entry.value,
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
}

