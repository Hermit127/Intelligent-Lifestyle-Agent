import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';

import '../../services/api_service.dart';
import '../../providers/token_provider.dart';
import '../../providers/learning_mode_provider.dart';
import '../../providers/ui_settings_provider.dart';
import '../../l10n/app_localizations.dart';
import '../../models/learning_mode.dart';

/// 智能出行助手页面
class TravelScreen extends StatefulWidget {
  const TravelScreen({super.key, this.extra});

  /// 语音助手跳转时传入的规划结果，直接展示。
  final Object? extra;

  @override
  State<TravelScreen> createState() => _TravelScreenState();
}

class _TravelScreenState extends State<TravelScreen> {
  final _textController = TextEditingController();
  final _preferencesController = TextEditingController();
  bool _isPlanning = false;
  Map<String, dynamic>? _planResult;
  LearningInsights? _learningInsights;
  
  // 天气相关
  Map<String, dynamic>? _weatherForecast;
  String _selectedPlanType = 'auto';
  bool _showPlanTypeDialog = false;

  // Dual-plan toggle state
  Map<String, dynamic>? _sunnyPlan;
  Map<String, dynamic>? _rainyPlan;
  String _activePlanView = 'sunny'; // 'sunny' or 'rainy'
  
  String _attractionMode = 'standard'; // exploratory/conservative/standard
  List<String> _userPreferences = [];
  
  // 新增：旅游天数选择
  int _selectedDays = 2; // 默认2天
  
  @override
  void initState() {
    super.initState();
    final e = widget.extra;
    if (e is Map<String, dynamic> && (e['success'] == true) && (e['itinerary'] != null)) {
      _planResult = e;
      _weatherForecast = e['weather_forecast'] as Map<String, dynamic>?;
      try {
        if (e['learning_insights'] != null) {
          _learningInsights = LearningInsights.fromJson(
            e['learning_insights'] as Map<String, dynamic>,
          );
        }
      } catch (_) {
        _learningInsights = null;
      }
    }
  }

  @override
  void dispose() {
    _textController.dispose();
    _preferencesController.dispose();
    super.dispose();
  }
  
  Future<void> _createPlan() async {
    final l10n = AppLocalizations.of(context)!;
    if (_textController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.enterTravelNeeds)),
      );
      return;
    }
    
    // 解析用户偏好（如果有输入）
    List<String> preferences = [];
    if (_preferencesController.text.trim().isNotEmpty) {
      preferences = _preferencesController.text
          .trim()
          .split(RegExp(r'[,，、]'))  // 支持多种分隔符
          .map((e) => e.trim())
          .where((e) => e.isNotEmpty)
          .toList();
    }
    
    setState(() {
      _isPlanning = true;
    });
    
    try {
      final apiService = ApiService();
      final learningMode = context.read<LearningModeProvider>().isLearningMode;
      
      final result = await apiService.createTravelPlan(
        textInput: _textController.text.trim(),
        days: _selectedDays,  // 新增:旅游天数
        learningMode: learningMode,
        planType: _selectedPlanType,
        attractionMode: _attractionMode,  // 新增景点推荐模式
        preferences: preferences.isNotEmpty ? preferences : null,  // 用户偏好
      );
      
      if (result != null && result['success'] == true) {
        setState(() {
          _planResult = result;
          _weatherForecast = result['weather_forecast'];

          // Capture dual plans if available (plan_type == 'both')
          if (result['sunny_plan'] != null) {
            _sunnyPlan = result['sunny_plan'] as Map<String, dynamic>;
          }
          if (result['rainy_plan'] != null) {
            _rainyPlan = result['rainy_plan'] as Map<String, dynamic>;
          }
          _activePlanView = 'sunny';
          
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
          SnackBar(content: Text(l10n.planningComplete)),
        );
      } else {
        throw Exception(l10n.error);
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.planningFailed(e.toString()))),
        );
      }
    } finally {
      setState(() {
        _isPlanning = false;
      });
    }
  }
  
  void _showPlanTypeSelector() {
    showDialog(
      context: context,
      builder: (ctx) {
        final l10n = AppLocalizations.of(ctx)!;
        return AlertDialog(
        title: Text(l10n.selectScheme),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            RadioListTile<String>(
              title: Text(l10n.smartRecommend),
              subtitle: Text(l10n.smartRecommendSubtitle),
              value: 'auto',
              groupValue: _selectedPlanType,
              onChanged: (value) {
                setState(() {
                  _selectedPlanType = value!;
                });
                Navigator.pop(ctx);
              },
            ),
            RadioListTile<String>(
              title: Text(l10n.sunnyOnly50),
              subtitle: Text(l10n.sunnySubtitle),
              value: 'sunny',
              groupValue: _selectedPlanType,
              onChanged: (value) {
                setState(() {
                  _selectedPlanType = value!;
                });
                Navigator.pop(ctx);
              },
            ),
            RadioListTile<String>(
              title: Text(l10n.rainyOnly50),
              subtitle: Text(l10n.rainySubtitle),
              value: 'rainy',
              groupValue: _selectedPlanType,
              onChanged: (value) {
                setState(() {
                  _selectedPlanType = value!;
                });
                Navigator.pop(ctx);
              },
            ),
            RadioListTile<String>(
              title: Text(l10n.dualScheme100),
              subtitle: Text(l10n.dualSubtitle),
              value: 'both',
              groupValue: _selectedPlanType,
              onChanged: (value) {
                setState(() {
                  _selectedPlanType = value!;
                });
                Navigator.pop(ctx);
              },
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: Text(l10n.cancel),
          ),
        ],
      );
      },
    );
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.intelligentTravel),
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
                color: const Color(0xFFE7F3FB).withValues(alpha: cardOpacity),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(
                  color: Colors.white.withValues(alpha: (cardOpacity * 0.75).clamp(0.00, 0.62)),
                  width: 1.2,
                ),
              ),
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: const Color(0xFFD4EEF8).withValues(alpha: 0.92),
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.luggage,
                      size: 48,
                      color: Color(0xFF0F2B44),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    l10n.describeTravelNeeds,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFF0F2B44),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    l10n.describeTravelNeedsDesc,
                    style: const TextStyle(color: Color(0xFF1F4666), fontSize: 14),
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            
            // 输入框
            TextField(
              controller: _textController,
              maxLines: 5,
              decoration: InputDecoration(
                hintText: l10n.needsPlaceholder,
                labelText: l10n.yourNeeds,
              ),
            ),
            const SizedBox(height: 16),
            
            // 用户偏好输入（手动输入）
            TextField(
              controller: _preferencesController,
              decoration: const InputDecoration(
                labelText: '个人偏好（选填）',
                hintText: '例如：历史，文化，美食，自然（用逗号分隔）',
                helperText: '输入您的旅游偏好，如：历史、文化、美食、亲子等',
                prefixIcon: Icon(Icons.favorite_border),
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),
            
            // 景点推荐模式选择
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.explore, size: 20),
                        const SizedBox(width: 8),
                        const Text(
                          '景点推荐模式',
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
                          child: _buildAttractionModeChip(
                            icon: '🔍',
                            label: '尝鲜模式',
                            subtitle: '小众景点',
                            value: 'exploratory',
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: _buildAttractionModeChip(
                            icon: '👤',
                            label: '保守模式',
                            subtitle: '基于偏好',
                            value: 'conservative',
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: _buildAttractionModeChip(
                            icon: '⚖️',
                            label: '标准模式',
                            subtitle: '推荐',
                            value: 'standard',
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            
            // 天数选择器 - 优化版本
            Card(
              elevation: 2,
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: Colors.blue.shade50,
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: const Icon(Icons.calendar_today, size: 24, color: Colors.blue),
                        ),
                        const SizedBox(width: 12),
                        const Text(
                          '旅游天数',
                          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                        ),
                        const Spacer(),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              colors: [Colors.blue.shade400, Colors.blue.shade600],
                            ),
                            borderRadius: BorderRadius.circular(20),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.blue.withOpacity(0.3),
                                blurRadius: 8,
                                offset: const Offset(0, 2),
                              ),
                            ],
                          ),
                          child: Text(
                            '$_selectedDays天',
                            style: const TextStyle(
                              fontSize: 20,
                              fontWeight: FontWeight.bold,
                              color: Colors.white,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [1, 2, 3, 4, 5, 7].map((days) {
                        final isSelected = _selectedDays == days;
                        return GestureDetector(
                          onTap: () {
                            setState(() {
                              _selectedDays = days;
                            });
                          },
                          child: Container(
                            width: 70,
                            height: 70,
                            decoration: BoxDecoration(
                              gradient: isSelected 
                                ? LinearGradient(
                                    begin: Alignment.topLeft,
                                    end: Alignment.bottomRight,
                                    colors: [Colors.blue.shade400, Colors.blue.shade600],
                                  )
                                : null,
                              color: isSelected ? null : Colors.grey.shade100,
                              borderRadius: BorderRadius.circular(16),
                              border: Border.all(
                                color: isSelected ? Colors.blue.shade700 : Colors.grey.shade300,
                                width: isSelected ? 3 : 1.5,
                              ),
                              boxShadow: isSelected ? [
                                BoxShadow(
                                  color: Colors.blue.withOpacity(0.4),
                                  blurRadius: 12,
                                  offset: const Offset(0, 4),
                                ),
                              ] : [],
                            ),
                            child: Column(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Text(
                                  '$days',
                                  style: TextStyle(
                                    fontSize: 28,
                                    fontWeight: FontWeight.bold,
                                    color: isSelected ? Colors.white : Colors.grey.shade700,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  '天',
                                  style: TextStyle(
                                    fontSize: 14,
                                    fontWeight: isSelected ? FontWeight.w600 : FontWeight.normal,
                                    color: isSelected ? Colors.white : Colors.grey.shade600,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            ),
            
            const SizedBox(height: 12),
            
            // 方案选择按钮
            OutlinedButton.icon(
              onPressed: _showPlanTypeSelector,
              icon: const Icon(Icons.wb_sunny_outlined, size: 20),
              label: Text(_getPlanTypeLabel()),
              style: OutlinedButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              ),
            ),
            
            const SizedBox(height: 12),
            
            // 生成按钮
            SizedBox(
              width: double.infinity,
              height: 56,
              child: ElevatedButton.icon(
                onPressed: _isPlanning ? null : _createPlan,
                icon: _isPlanning
                    ? const SizedBox(
                        height: 24,
                        width: 24,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.5,
                          valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                        ),
                      )
                    : const Icon(Icons.auto_awesome, size: 24),
                label: Text(
                  _isPlanning ? l10n.generating : l10n.generateItinerary,
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                ),
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.blue,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                ),
              ),
            ),
            
            // 示例提示
            if (_planResult == null) ...[
              const SizedBox(height: 24),
              Card(
                color: Colors.blue.shade50,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                        Row(
                        children: [
                          Icon(Icons.lightbulb, color: Colors.blue.shade700),
                          const SizedBox(width: 8),
                          Text(
                            l10n.trySaying,
                            style: TextStyle(
                              fontWeight: FontWeight.bold,
                              color: Colors.blue.shade700,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(l10n.travelExample1),
                      Text(l10n.travelExample2),
                      Text(l10n.travelExample3),
                    ],
                  ),
                ),
              ),
            ],
            
            // 显示行程结果
            if (_planResult != null) ...[
              const SizedBox(height: 24),
              
              // 酒店推荐按钮
              _buildHotelRecommendButton(),
              
              // 地图展示（如果有地图数据）
              _buildMapSection(),
              
              // 实时天气（如果有）
              _buildRealTimeWeather(),
              
              // 天气预报信息
              _buildWeatherInfo(),
              
              // 学习模式洞察（如果有）
              if (_learningInsights != null)
                _buildLearningInsightsSection(),
              
              // 普通结果展示
              _buildPlanResult(),
            ],
          ],
        ),
      ),
    );
  }
  
  Widget _buildHotelRecommendButton() {
    final destination = _planResult?['destination'];
    final itinerary = _planResult?['itinerary'];
    
    if (destination == null || itinerary == null) {
      return const SizedBox.shrink();
    }
    
    return Card(
      color: Colors.blue.shade50,
      margin: const EdgeInsets.only(bottom: 16),
      child: InkWell(
        onTap: () {
          // 导航到酒店推荐界面，传递目的地和行程数据
          context.push('/hotel-recommend', extra: {
            'destination': destination,
            'itinerary': itinerary,
          });
        },
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: Colors.blue,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Icon(Icons.hotel, color: Colors.white, size: 28),
              ),
              const SizedBox(width: 16),
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '推荐附近酒店',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    SizedBox(height: 4),
                    Text(
                      '基于行程自动推荐合适的住宿',
                      style: TextStyle(fontSize: 14, color: Colors.grey),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.arrow_forward_ios, color: Colors.blue),
            ],
          ),
        ),
      ),
    );
  }
  
  Widget _buildPlanResult() {
    final l10n = AppLocalizations.of(context)!;
    final title = _planResult?['title'] ?? '';
    final itinerary = _planResult?['itinerary'] as List? ?? [];
    final weather = _planResult?['weather_summary'];
    final tips = _planResult?['tips'] as List? ?? [];
    
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // 标题卡片
        Card(
          color: Colors.blue.shade50,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                if (weather != null) ...[
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      const Icon(Icons.wb_sunny, size: 16),
                      const SizedBox(width: 4),
                      Expanded(
                        child: Text(
                          weather,
                          style: TextStyle(color: Colors.grey.shade700),
                        ),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        // Dual-plan toggle (sunny/rainy)
        if (_sunnyPlan != null && _rainyPlan != null)
          _buildDualPlanToggle(),

        // 时间轴视图（如果有）
        _buildTimelineView(),
        
        // 行程时间轴
        Text(
          l10n.itinerarySchedule,
          style: const TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 8),
        ...itinerary.asMap().entries.map((entry) {
          final index = entry.key;
          final day = entry.value;
          return _buildDayItinerary(day as Map<String, dynamic>? ?? {});
        }),
        
        // 旅游小贴士
        if (tips.isNotEmpty) ...[
          const SizedBox(height: 16),
          Text(
            l10n.travelTips,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.bold,
            ),
          ),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: tips.asMap().entries.map((entry) {
                  final tip = entry.value;
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text('• ${tip.toString()}'),
                  );
                }).toList(),
              ),
            ),
          ),
        ],

        // Cross-domain dining recommendations
        _buildMealRecommendations(),
      ],
    );
  }

  Widget _buildMealRecommendations() {
    final crossDomain = _planResult?['cross_domain_linkage'] as Map<String, dynamic>?;
    if (crossDomain == null) return const SizedBox.shrink();

    final meals = crossDomain['meal_insertions'] as List? ?? [];
    final balanceNotes = crossDomain['balance_notes'] as List? ?? [];

    if (meals.isEmpty) return const SizedBox.shrink();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 16),
        Row(
          children: [
            Icon(Icons.restaurant, color: Colors.orange.shade700),
            const SizedBox(width: 8),
            const Text(
              '餐饮推荐',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
          ],
        ),
        const SizedBox(height: 8),
        ...meals.map((meal) {
          final m = meal as Map<String, dynamic>? ?? {};
          final mealType = m['meal_type'] ?? 'lunch';
          final mealLabel = {'breakfast': '早餐', 'lunch': '午餐', 'dinner': '晚餐'}[mealType] ?? mealType;
          final icon = {'breakfast': Icons.free_breakfast, 'lunch': Icons.lunch_dining, 'dinner': Icons.dinner_dining}[mealType] ?? Icons.restaurant;

          return Card(
            margin: const EdgeInsets.only(bottom: 8),
            color: Colors.orange.shade50,
            child: ListTile(
              leading: Icon(icon, color: Colors.orange.shade700),
              title: Text('$mealLabel：${m['restaurant_name'] ?? ''}'),
              subtitle: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (m['address'] != null)
                    Text(m['address'], style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                  if (m['reason'] != null)
                    Text(m['reason'], style: const TextStyle(fontSize: 12)),
                  if (m['estimated_cost'] != null)
                    Text('人均约 ${m['estimated_cost']} 元', style: TextStyle(fontSize: 12, color: Colors.orange.shade800)),
                ],
              ),
              isThreeLine: true,
            ),
          );
        }),
        if (balanceNotes.isNotEmpty) ...[
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: balanceNotes.map((note) =>
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Text('• ${note.toString()}', style: const TextStyle(fontSize: 13)),
                  ),
                ).toList(),
              ),
            ),
          ),
        ],
      ],
    );
  }

  
  /// 时间轴视图展示 - 简化版本
  Widget _buildTimelineView() {
    // 暂时禁用时间轴,避免类型错误
    return const SizedBox.shrink();
  }
  
  IconData _getTimelineIcon(String? iconType) {
    switch (iconType) {
      case 'attraction':
        return Icons.place;
      case 'meal':
        return Icons.restaurant;
      case 'transport':
        return Icons.directions_car;
      case 'hotel':
        return Icons.hotel;
      default:
        return Icons.circle;
    }
  }
  
  Widget _buildDualPlanToggle() {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                '双方案切换',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: _buildPlanToggleButton(
                      icon: Icons.wb_sunny,
                      label: '晴天方案',
                      isActive: _activePlanView == 'sunny',
                      color: Colors.orange,
                      onTap: () {
                        setState(() {
                          _activePlanView = 'sunny';
                          _planResult = {..._planResult!, ..._sunnyPlan!};
                        });
                      },
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildPlanToggleButton(
                      icon: Icons.umbrella,
                      label: '雨天方案',
                      isActive: _activePlanView == 'rainy',
                      color: Colors.blue,
                      onTap: () {
                        setState(() {
                          _activePlanView = 'rainy';
                          _planResult = {..._planResult!, ..._rainyPlan!};
                        });
                      },
                    ),
                  ),
                ],
              ),
              if (_activePlanView == 'rainy') ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: Colors.blue.shade50,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Row(
                    children: [
                      Icon(Icons.info_outline, size: 16, color: Colors.blue.shade700),
                      const SizedBox(width: 8),
                      const Expanded(
                        child: Text(
                          '雨天方案已优先室内景点，并缩短户外停留时间',
                          style: TextStyle(fontSize: 12),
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
    );
  }

  Widget _buildPlanToggleButton({
    required IconData icon,
    required String label,
    required bool isActive,
    required Color color,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
        decoration: BoxDecoration(
          color: isActive ? color.withValues(alpha: 0.15) : Colors.grey.shade100,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: isActive ? color : Colors.grey.shade300,
            width: isActive ? 2 : 1,
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, color: isActive ? color : Colors.grey, size: 20),
            const SizedBox(width: 8),
            Text(
              label,
              style: TextStyle(
                color: isActive ? color : Colors.grey,
                fontWeight: isActive ? FontWeight.bold : FontWeight.normal,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildDayItinerary(Map<String, dynamic> day) {
    final dayTitle = day['day_title'] ?? '';
    final activities = day['activities'] as List? ?? [];
    
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              dayTitle,
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            ...activities.asMap().entries.map((entry) {
              final activity = entry.value as Map<String, dynamic>? ?? {};
              return _buildActivityItem(activity);
            }),
          ],
        ),
      ),
    );
  }
  
  Widget _buildActivityItem(Map<String, dynamic> activity) {
    final time = activity['time']?.toString() ?? '';
    final title = activity['title']?.toString() ?? '';
    final description = activity['description']?.toString();
    final duration = activity['duration']?.toString();
    final address = activity['address']?.toString();
    final ticketLink = activity['ticket_link']?.toString();
    final mapLink = activity['map_link']?.toString();
    
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // 时间轴指示器
          Column(
            children: [
              Container(
                width: 12,
                height: 12,
                decoration: BoxDecoration(
                  color: Colors.blue,
                  shape: BoxShape.circle,
                  border: Border.all(color: Colors.blue.shade100!, width: 3),
                ),
              ),
              Container(
                width: 2,
                height: 60,
                color: Colors.blue.shade100,
              ),
            ],
          ),
          const SizedBox(width: 16),
          // 活动内容
          Expanded(
            child: Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.blue.shade50,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: Colors.blue.shade100!,
                  width: 1.5,
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: Colors.blue,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          time,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.bold,
                            color: Colors.white,
                          ),
                        ),
                      ),
                      if (duration != null) ...[
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          decoration: BoxDecoration(
                            color: Colors.orange.shade100,
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Row(
                            children: [
                              Icon(Icons.access_time, size: 14, color: Colors.orange.shade700),
                              const SizedBox(width: 4),
                              Text(
                                duration,
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.orange.shade700,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  if (description != null) ...[
                    const SizedBox(height: 6),
                    Text(
                      description,
                      style: TextStyle(
                        fontSize: 14,
                        color: Colors.grey.shade700,
                        height: 1.4,
                      ),
                    ),
                  ],
                  if (address != null) ...[
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Icon(Icons.location_on, size: 16, color: Colors.grey.shade600),
                        const SizedBox(width: 4),
                        Expanded(
                          child: Text(
                            address,
                            style: TextStyle(
                              fontSize: 13,
                              color: Colors.grey.shade600,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                  if (ticketLink != null || mapLink != null) ...[
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        if (mapLink != null)
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: () {
                                // 打开地图导航
                                _openUrl(mapLink);
                              },
                              icon: const Icon(Icons.navigation, size: 16),
                              label: const Text('导航', style: TextStyle(fontSize: 12)),
                              style: OutlinedButton.styleFrom(
                                padding: const EdgeInsets.symmetric(vertical: 8),
                              ),
                            ),
                          ),
                        if (ticketLink != null && mapLink != null)
                          const SizedBox(width: 8),
                        if (ticketLink != null)
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: () {
                                // 打开购票链接
                                _openUrl(ticketLink);
                              },
                              icon: const Icon(Icons.confirmation_number, size: 16),
                              label: const Text('购票', style: TextStyle(fontSize: 12)),
                              style: OutlinedButton.styleFrom(
                                padding: const EdgeInsets.symmetric(vertical: 8),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
  
  void _openUrl(String url) async {
    // 使用 url_launcher 打开链接
    // 这里简化处理，实际应该使用 url_launcher 包
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('打开链接: $url')),
    );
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
  
  Widget _buildLearningInsightsSection() {
    if (_learningInsights == null) return const SizedBox.shrink();
    
    final isZh = Localizations.localeOf(context).languageCode == 'zh';
    
    return Column(
      children: [
        Card(
          margin: const EdgeInsets.all(16),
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
                      isZh ? '决策标签' : 'Decision Tags',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                  ],
                ),
                const SizedBox(height: 12),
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
                      backgroundColor: Colors.blue.shade50,
                    );
                  }).toList(),
                ),
                
                if (_learningInsights!.keyFactors.isNotEmpty) ...[
                  const SizedBox(height: 16),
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
        
        _buildReasoningStepsSection(isZh),
        _buildSaveTemplateButton(),
      ],
    );
  }
  
  Widget _buildReasoningStepsSection(bool isZh) {
    if (_learningInsights == null) return const SizedBox.shrink();
    
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: ExpansionTile(
        leading: const Icon(Icons.psychology, color: Colors.blue),
        title: Text(isZh ? '查看规划思考过程' : 'View Reasoning Process'),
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
                          backgroundColor: Colors.blue,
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
                
                if (_learningInsights!.alternatives.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  const Divider(),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      const Icon(Icons.tips_and_updates, size: 20, color: Colors.orange),
                      const SizedBox(width: 8),
                      Text(
                        isZh ? '备选方案' : 'Alternatives',
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  ..._learningInsights!.alternatives.map((alt) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('• '),
                          Expanded(child: Text(alt)),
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
  
  Widget _buildSaveTemplateButton() {
    if (_planResult == null) return const SizedBox.shrink();
    
    final isZh = Localizations.localeOf(context).languageCode == 'zh';
    
    return Padding(
      padding: const EdgeInsets.all(16),
      child: OutlinedButton.icon(
        onPressed: _saveAsTemplate,
        icon: const Icon(Icons.bookmark_add),
        label: Text(isZh ? '收藏为我的模板' : 'Save as Template'),
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(double.infinity, 48),
        ),
      ),
    );
  }
  
  Future<void> _saveAsTemplate() async {
    final isZh = Localizations.localeOf(context).languageCode == 'zh';
    final controller = TextEditingController();
    
    final result = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(isZh ? '保存模板' : 'Save Template'),
        content: TextField(
          controller: controller,
          decoration: InputDecoration(
            hintText: isZh ? '例如：周末亲子苏州游' : 'e.g., Weekend family trip',
            labelText: isZh ? '模板名称' : 'Template Name',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(isZh ? '取消' : 'Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, controller.text),
            child: Text(isZh ? '保存' : 'Save'),
          ),
        ],
      ),
    );
    
    if (result != null && result.isNotEmpty && _planResult != null) {
      final apiService = ApiService();
      final saveResult = await apiService.saveTemplate(
        templateName: result,
        planId: _planResult!['plan_id'],
      );
      
      if (saveResult != null && saveResult['success'] == true && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(isZh ? '模板已保存' : 'Template saved')),
        );
      }
    }
  }
  
  String _getPlanTypeLabel() {
    switch (_selectedPlanType) {
      case 'sunny':
        return '方案：仅晴天（50 Tokens）';
      case 'rainy':
        return '方案：仅雨天（50 Tokens）';
      case 'both':
        return '方案：双方案（100 Tokens）';
      case 'auto':
      default:
        return '方案：智能推荐';
    }
  }
  
  Widget _buildAttractionModeChip({
    required String icon,
    required String label,
    required String subtitle,
    required String value,
  }) {
    final isSelected = _attractionMode == value;
    
    return GestureDetector(
      onTap: () {
        setState(() {
          _attractionMode = value;
        });
        
        String message = '';
        switch (value) {
          case 'exploratory':
            message = '已选择尝新模式：将推荐小众景点';
            break;
          case 'conservative':
            message = '已选择保守模式：将根据您的偏好推荐';
            break;
          case 'standard':
            message = '已选择标准模式：兼顾热门和小众';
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
          color: isSelected ? Colors.blue.withOpacity(0.1) : Colors.grey.withOpacity(0.05),
          border: Border.all(
            color: isSelected ? Colors.blue : Colors.grey.withOpacity(0.3),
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
                color: isSelected ? Colors.blue : Colors.black87,
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 2),
            Text(
              subtitle,
              style: TextStyle(
                fontSize: 11,
                color: isSelected ? Colors.blue : Colors.grey.shade600,
              ),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
  
  /// 地图展示区域 - 使用静态地图图片
  Widget _buildMapSection() {
    final attractions = _planResult?['attractions'] as List?;
    final mapConfig = _planResult?['map_config'];
    
    // 调试日志
    print('=== 地图调试信息 ===');
    print('mapConfig: $mapConfig');
    print('attractions: $attractions');
    print('attractions length: ${attractions?.length}');
    
    if (attractions == null || attractions.isEmpty) {
      print('⚠️ 景点列表为空，不显示地图');
      return const SizedBox.shrink();
    }
    
    // 获取地图中心点
    double? centerLat;
    double? centerLng;
    if (mapConfig != null && mapConfig is Map) {
      final center = mapConfig['center'];
      if (center != null && center is Map) {
        centerLat = _toDouble(center['latitude']);
        centerLng = _toDouble(center['longitude']);
      }
    }
    
    // 如果没有中心点，尝试从第一个景点获取
    if (centerLat == null || centerLng == null) {
      print('⚠️ 地图配置中心点为空，尝试从景点列表获取');
      if (attractions.isNotEmpty) {
        final firstAttr = attractions[0] as Map<String, dynamic>?;
        if (firstAttr != null) {
          final location = firstAttr['location'];
          if (location != null && location is Map) {
            centerLat = _toDouble(location['latitude']);
            centerLng = _toDouble(location['longitude']);
            print('✅ 从第一个景点获取中心点: $centerLat, $centerLng');
          }
        }
      }
    }
    
    print('中心点坐标: lat=$centerLat, lng=$centerLng');
    
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Icon(Icons.place, color: Colors.blue),
            const SizedBox(width: 8),
            const Text(
              '景点地图',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const Spacer(),
            Text(
              '共 ${attractions.length} 个景点',
              style: TextStyle(color: Colors.grey.shade600, fontSize: 14),
            ),
          ],
        ),
        const SizedBox(height: 12),
        
        // 使用高德地图静态图片API
        if (centerLat != null && centerLng != null) ...[
          Container(
            height: 200,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: Colors.grey.shade300),
            ),
            clipBehavior: Clip.antiAlias,
            child: Image.network(
              _buildStaticMapUrl(centerLat, centerLng, attractions),
              fit: BoxFit.cover,
              errorBuilder: (context, error, stackTrace) {
                return Container(
                  color: Colors.grey.shade100,
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(Icons.map, size: 48, color: Colors.grey.shade400),
                      const SizedBox(height: 8),
                      Text(
                        '地图加载失败',
                        style: TextStyle(color: Colors.grey.shade600),
                      ),
                    ],
                  ),
                );
              },
              loadingBuilder: (context, child, loadingProgress) {
                if (loadingProgress == null) return child;
                return Container(
                  color: Colors.grey.shade100,
                  child: Center(
                    child: CircularProgressIndicator(
                      value: loadingProgress.expectedTotalBytes != null
                          ? loadingProgress.cumulativeBytesLoaded /
                              loadingProgress.expectedTotalBytes!
                          : null,
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 12),
          
          // AI路线推荐卡片
          _buildRouteRecommendation(attractions),
          const SizedBox(height: 12),
        ],
        
        // 景点列表
        Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: Colors.grey.shade300),
          ),
          child: ListView.separated(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            itemCount: attractions.length,
            separatorBuilder: (context, index) => Divider(height: 1, color: Colors.grey.shade200),
            itemBuilder: (context, index) {
              final attrMap = attractions[index] as Map<String, dynamic>? ?? {};
              final name = attrMap['name']?.toString() ?? '未知景点';
              final address = attrMap['address']?.toString();
              final visitTime = attrMap['visit_time']?.toString();
              
              // 安全转换 visit_order
              int displayOrder = index + 1;
              final visitOrder = attrMap['visit_order'];
              if (visitOrder is int) {
                displayOrder = visitOrder;
              } else if (visitOrder is String) {
                displayOrder = int.tryParse(visitOrder) ?? (index + 1);
              }
              
              // 显眼的emoji标记 (根据景点类型)
              String emoji = _getAttractionEmoji(attrMap['type']?.toString() ?? '');
              
              return ListTile(
                leading: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    // 显眼的emoji图标
                    Text(
                      emoji,
                      style: const TextStyle(fontSize: 28),
                    ),
                    const SizedBox(width: 4),
                    // 序号标记
                    Container(
                      width: 28,
                      height: 28,
                      decoration: BoxDecoration(
                        color: Colors.red,
                        shape: BoxShape.circle,
                        boxShadow: [
                          BoxShadow(
                            color: Colors.red.withOpacity(0.3),
                            blurRadius: 4,
                            offset: const Offset(0, 2),
                          ),
                        ],
                      ),
                      child: Center(
                        child: Text(
                          '$displayOrder',
                          style: const TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 14,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
                title: Text(
                  name,
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (address != null && address.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          Icon(Icons.location_on, size: 14, color: Colors.grey.shade600),
                          const SizedBox(width: 4),
                          Expanded(
                            child: Text(
                              address,
                              style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                            ),
                          ),
                        ],
                      ),
                    ],
                    if (visitTime != null && visitTime.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          Icon(Icons.access_time, size: 14, color: Colors.grey.shade600),
                          const SizedBox(width: 4),
                          Text(
                            visitTime,
                            style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              );
            },
          ),
        ),
        const SizedBox(height: 16),
      ],
    );
  }
  
  /// 生成高德地图静态图片URL
  String _buildStaticMapUrl(double lat, double lng, List attractions) {
    // 使用高德地图静态图API
    // 文档: https://lbs.amap.com/api/webservice/guide/api/staticmaps
    final apiKey = '476f2a1254a75e35740c3551683deddb';
    
    // 构建标记点参数 - 每个标记都需要单独的标签
    List<String> markerList = [];
    for (int i = 0; i < attractions.length && i < 10; i++) {
      final attr = attractions[i] as Map<String, dynamic>? ?? {};
      final location = attr['location'];
      if (location != null && location is Map) {
        final attrLng = _toDouble(location['longitude']);
        final attrLat = _toDouble(location['latitude']);
        if (attrLng != null && attrLat != null) {
          // 使用序号作为标记标签: -1 表示小标记, 0xFF0000 是红色
          markerList.add('mid,0xFF0000,${i + 1}:$attrLng,$attrLat');
        }
      }
    }
    
    // 如果没有标记点，就不添加 markers 参数
    final markersParam = markerList.isNotEmpty ? '&markers=${markerList.join('|')}' : '';
    
    // 构建URL - 修复markers参数位置
    final url = 'https://restapi.amap.com/v3/staticmap?'
        'location=$lng,$lat&'
        'zoom=13&'
        'size=600*300&'
        'scale=2$markersParam&'  // 移除多余空格
        'key=$apiKey';
    
    print('📍 地图URL: $url');
    print('📍 标记点数量: ${markerList.length}');
    return url;
  }
  
  /// AI路线推荐组件
  Widget _buildRouteRecommendation(List attractions) {
    if (attractions.length < 2) return const SizedBox.shrink();
    
    // 从后端获取路线信息
    final routeInfo = _planResult?['route'];
    
    return Card(
      color: Colors.blue.shade50,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.route, color: Colors.blue, size: 20),
                const SizedBox(width: 8),
                const Text(
                  '🤖 AI推荐游览路线',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: Colors.blue,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            
            // 路线流程图
            ...List.generate(attractions.length, (index) {
              final attr = attractions[index] as Map<String, dynamic>? ?? {};
              final name = attr['name']?.toString() ?? '景点${index + 1}';
              final emoji = _getAttractionEmoji(attr['type']?.toString() ?? '');
              final visitTime = attr['visit_time']?.toString() ?? '';
              final duration = attr['duration']?.toString() ?? '';
              
              return Column(
                children: [
                  Row(
                    children: [
                      // Emoji + 序号
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: Colors.white,
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.blue, width: 2),
                        ),
                        child: Center(
                          child: Text(
                            emoji,
                            style: const TextStyle(fontSize: 20),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      // 景点信息
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 6,
                                    vertical: 2,
                                  ),
                                  decoration: BoxDecoration(
                                    color: Colors.red,
                                    borderRadius: BorderRadius.circular(4),
                                  ),
                                  child: Text(
                                    '${index + 1}',
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontSize: 12,
                                      fontWeight: FontWeight.bold,
                                    ),
                                  ),
                                ),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    name,
                                    style: const TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                            if (visitTime.isNotEmpty || duration.isNotEmpty) ...[
                              const SizedBox(height: 4),
                              Text(
                                '${visitTime.isNotEmpty ? "⏰ $visitTime" : ""}${visitTime.isNotEmpty && duration.isNotEmpty ? " · " : ""}${duration.isNotEmpty ? "⏱️ $duration" : ""}',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.grey.shade700,
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                    ],
                  ),
                  if (index < attractions.length - 1) ...[
                    Padding(
                      padding: const EdgeInsets.only(left: 20, top: 4, bottom: 4),
                      child: Row(
                        children: [
                          const Icon(Icons.arrow_downward, size: 16, color: Colors.blue),
                          const SizedBox(width: 8),
                          Text(
                            _getRouteTime(routeInfo, index),
                            style: TextStyle(
                              fontSize: 12,
                              color: Colors.grey.shade600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ],
              );
            }),
            
            const SizedBox(height: 12),
            const Divider(),
            const SizedBox(height: 8),
            
            // 总结信息
            Row(
              children: [
                const Icon(Icons.info_outline, size: 16, color: Colors.blue),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    _getRouteSummary(routeInfo, attractions.length),
                    style: TextStyle(
                      fontSize: 13,
                      color: Colors.grey.shade700,
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
  
  /// 获取两个景点之间的路程时间和交通方式
  String _getRouteTime(dynamic routeInfo, int fromIndex) {
    if (routeInfo == null || routeInfo is! Map) {
      return '🚶 步行 · 约15分钟';
    }
    
    final routes = routeInfo['routes'] as List?;
    if (routes == null || routes.isEmpty) {
      return '🚶 步行 · 约15分钟';
    }
    
    // 查找对应的路线段
    for (var route in routes) {
      if (route is Map) {
        final from = route['from_index'];
        if (from == fromIndex || from == fromIndex + 1) {
          // 获取交通方式信息
          final transportMode = route['transport_mode'];
          String icon = '🚶';
          String modeName = '步行';
          String description = '';
          
          if (transportMode != null && transportMode is Map) {
            icon = transportMode['icon']?.toString() ?? '🚶';
            modeName = transportMode['name']?.toString() ?? '步行';
            description = transportMode['description']?.toString() ?? '';
          }
          
          // 获取距离和时间
          final duration = route['duration'];
          final distance = route['distance'];
          
          if (duration != null && distance != null) {
            final minutes = (duration is int ? duration : int.tryParse(duration.toString()) ?? 0) ~/ 60;
            final km = ((distance is int ? distance : int.tryParse(distance.toString()) ?? 0) / 1000).toStringAsFixed(1);
            
            // 如果有详细描述,使用描述;否则使用距离和时间
            if (description.isNotEmpty) {
              return '$icon $modeName · ${km}km · $description';
            } else {
              return '$icon $modeName · ${km}km · 约${minutes}分钟';
            }
          }
        }
      }
    }
    
    return '🚶 步行 · 约15分钟';
  }
  
  /// 获取路线总结
  String _getRouteSummary(dynamic routeInfo, int attractionCount) {
    if (routeInfo == null || routeInfo is! Map) {
      return 'AI已智能规划游览路线，推荐合适的交通方式，让您的旅程更轻松！';
    }
    
    final totalDistance = routeInfo['total_distance'];
    final totalDuration = routeInfo['total_duration'];
    final routes = routeInfo['routes'] as List?;
    
    // 统计不同交通方式
    int walkCount = 0;
    int transitCount = 0;
    int taxiCount = 0;
    
    if (routes != null) {
      for (var route in routes) {
        if (route is Map) {
          final transport = route['transport_mode'];
          if (transport is Map) {
            final mode = transport['mode']?.toString() ?? 'walk';
            if (mode == 'walk') walkCount++;
            else if (mode == 'transit' || mode == 'bike') transitCount++;
            else if (mode == 'taxi') taxiCount++;
          }
        }
      }
    }
    
    if (totalDistance != null && totalDuration != null) {
      final km = ((totalDistance is int ? totalDistance : int.tryParse(totalDistance.toString()) ?? 0) / 1000).toStringAsFixed(1);
      final hours = ((totalDuration is int ? totalDuration : int.tryParse(totalDuration.toString()) ?? 0) / 3600).toStringAsFixed(1);
      
      // 生成交通方式说明
      List<String> transportDesc = [];
      if (walkCount > 0) transportDesc.add('步行${walkCount}段');
      if (transitCount > 0) transportDesc.add('公交/地铁${transitCount}段');
      if (taxiCount > 0) transportDesc.add('打车${taxiCount}段');
      
      String transportInfo = transportDesc.isNotEmpty ? '（${transportDesc.join('、')}）' : '';
      
      return 'AI智能路线：全程约${km}km，预计${hours}小时$transportInfo。已根据距离优化交通方式！';
    }
    
    return 'AI已智能规划游览路线，推荐合适的交通方式，让您的旅程更轻松！';
  }
  
  /// 根据景点类型返回emoji
  String _getAttractionEmoji(String type) {
    // 根据高德地图的type字段判断景点类型
    if (type.contains('风景名胜') || type.contains('公园')) return '🏞️';
    if (type.contains('博物馆') || type.contains('展览')) return '🏛️';
    if (type.contains('购物') || type.contains('商场')) return '🛍️';
    if (type.contains('美食') || type.contains('餐饮')) return '🍜';
    if (type.contains('寺庙') || type.contains('宗教')) return '⛩️';
    if (type.contains('古迹') || type.contains('遗址')) return '🏯';
    if (type.contains('游乐') || type.contains('主题公园')) return '🎢';
    if (type.contains('动物园') || type.contains('水族馆')) return '🦁';
    if (type.contains('海滩') || type.contains('海边')) return '🏖️';
    if (type.contains('山') || type.contains('登山')) return '⛰️';
    if (type.contains('塔') || type.contains('楼')) return '🗼';
    if (type.contains('街道') || type.contains('步行街')) return '🚶';
    return '📍'; // 默认地点图标
  }
  
  /// 安全地转换为double
  double? _toDouble(dynamic value) {
    if (value == null) return null;
    if (value is double) return value;
    if (value is int) return value.toDouble();
    if (value is String) return double.tryParse(value);
    return null;
  }
  
  /// 实时天气展示
  Widget _buildRealTimeWeather() {
    final weather = _planResult?['real_time_weather'];
    if (weather == null) return const SizedBox.shrink();
    
    final weatherType = weather['weather_type']?.toString() ?? '';
    final temperature = weather['temperature']?.toString() ?? '';
    final humidity = weather['humidity']?.toString() ?? '';
    final windPower = weather['wind_power']?.toString() ?? '';
    final reportTime = weather['report_time']?.toString() ?? '';
    
    IconData weatherIcon = Icons.wb_sunny;
    Color weatherColor = Colors.orange;
    
    if (weatherType.contains('雨')) {
      weatherIcon = Icons.umbrella;
      weatherColor = Colors.blue;
    } else if (weatherType.contains('云') || weatherType.contains('阴')) {
      weatherIcon = Icons.cloud;
      weatherColor = Colors.grey;
    }
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(weatherIcon, color: weatherColor),
                const SizedBox(width: 8),
                const Text(
                  '实时天气',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
                const Spacer(),
                if (reportTime.isNotEmpty)
                  Text(
                    reportTime,
                    style: TextStyle(color: Colors.grey.shade600, fontSize: 12),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                _buildWeatherItem(
                  Icons.wb_sunny,
                  weatherType,
                  weatherColor,
                ),
                if (temperature.isNotEmpty)
                  _buildWeatherItem(
                    Icons.thermostat,
                    '${temperature}°C',
                    Colors.red,
                  ),
                if (humidity.isNotEmpty)
                  _buildWeatherItem(
                    Icons.water_drop,
                    '${humidity}%',
                    Colors.blue,
                  ),
                if (windPower.isNotEmpty)
                  _buildWeatherItem(
                    Icons.air,
                    '$windPower级',
                    Colors.green,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
  
  Widget _buildWeatherItem(IconData icon, String text, Color color) {
    return Column(
      children: [
        Icon(icon, color: color, size: 28),
        const SizedBox(height: 4),
        Text(
          text,
          style: TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w500,
            color: Colors.grey.shade800,
          ),
        ),
      ],
    );
  }
  
  Widget _buildWeatherInfo() {
    if (_weatherForecast == null) return const SizedBox.shrink();
    
    final rainProb = _weatherForecast!['overall_rain_probability'] ?? 0;
    final recommendation = _weatherForecast!['recommendation'] ?? '';
    final forecastDays = _weatherForecast!['forecast_days'] as List? ?? [];
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  rainProb > 60 ? Icons.umbrella : Icons.wb_sunny,
                  color: rainProb > 60 ? Colors.blue : Colors.orange,
                ),
                const SizedBox(width: 8),
                const Text(
                  '天气预报',
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                const Text('降雨概率：'),
                Text(
                  '$rainProb%',
                  style: TextStyle(
                    fontSize: 24,
                    fontWeight: FontWeight.bold,
                    color: rainProb > 60 ? Colors.blue : (rainProb > 40 ? Colors.orange : Colors.green),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: Colors.blue.shade50,
                borderRadius: BorderRadius.circular(8),
              ),
              child: Text(recommendation),
            ),
            if (forecastDays.isNotEmpty) ...[
              const SizedBox(height: 12),
              const Divider(),
              const SizedBox(height: 8),
              ...forecastDays.asMap().entries.map((entry) {
                final day = entry.value as Map<String, dynamic>? ?? {};
                final rainProb = day['rain_probability'];
                int rainProbInt = 0;
                if (rainProb is int) {
                  rainProbInt = rainProb;
                } else if (rainProb is String) {
                  rainProbInt = int.tryParse(rainProb) ?? 0;
                }
                
                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(day['date']?.toString() ?? ''),
                      Text(day['weather_type']?.toString() ?? ''),
                      Text(day['temperature_range']?.toString() ?? ''),
                      Text(
                        '$rainProbInt%',
                        style: TextStyle(
                          color: rainProbInt > 50 ? Colors.blue : Colors.grey,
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
    );
  }
}

