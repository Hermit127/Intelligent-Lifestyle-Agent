import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../services/api_service.dart';
import '../../providers/token_provider.dart';
import '../../providers/learning_mode_provider.dart';
import '../../providers/ui_settings_provider.dart';
import '../../l10n/app_localizations.dart';
import '../../models/learning_mode.dart';
import '../../widgets/amap_widget.dart';
import '../../widgets/liquid_glass.dart';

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
  String _selectedMapPointKey = 'all';
  bool _showMealMarkersOnMap = true;
  
  @override
  void initState() {
    super.initState();
    final e = _normalizeExtraPayload(widget.extra);
    if (e is Map<String, dynamic> && (e['success'] == true) && (e['itinerary'] != null)) {
      _planResult = e;
      _weatherForecast = e['weather_forecast'] as Map<String, dynamic>?;
      _selectedMapPointKey = 'all';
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

  Object? _normalizeExtraPayload(Object? raw) {
    if (raw == null) return null;
    if (raw is Map<String, dynamic>) return raw;
    if (raw is String) {
      final text = raw.trim();
      if (text.isEmpty) return null;
      try {
        final decoded = jsonDecode(text);
        if (decoded is Map<String, dynamic>) {
          return decoded;
        }
      } catch (_) {
        // 忽略无效 JSON，避免 "The document is empty" 这类解析异常影响输入区域。
      }
    }
    return null;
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
          _selectedMapPointKey = 'all';
          _showMealMarkersOnMap = true;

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
      backgroundColor: const Color(0xFFF0F4F8),
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
          20, MediaQuery.of(context).padding.top + 12, 20, 100),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildTopNavBar(l10n),
            const SizedBox(height: 20),
            _buildHeroCard(l10n, cardOpacity),
            const SizedBox(height: 24),
            _buildInputSection(l10n),
            const SizedBox(height: 24),
            _buildAttractionModeSection(),
            const SizedBox(height: 24),
            _buildDaysSelector(),
            const SizedBox(height: 20),
            _buildPlanTypeHintBar(),
            const SizedBox(height: 16),
            _buildGenerateButton(l10n),
            if (_planResult == null) ...[
              const SizedBox(height: 24),
              _buildExamplesCard(l10n),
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
  

  List<BoxShadow> _neumorphicShadow({double intensity = 1.0}) => [
    BoxShadow(
      color: Colors.white.withOpacity(0.8 * intensity),
      offset: const Offset(-4, -4),
      blurRadius: 10,
    ),
    BoxShadow(
      color: const Color(0xFFD1D9E6).withOpacity(0.45 * intensity),
      offset: const Offset(4, 4),
      blurRadius: 10,
    ),
  ];

  Widget _buildTopNavBar(AppLocalizations l10n) {
    return Row(
      children: [
        GestureDetector(
          onTap: () => context.pop(),
          child: Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              shape: BoxShape.circle,
              boxShadow: _neumorphicShadow(),
            ),
            child: const Icon(
              Icons.arrow_back_ios_new,
              size: 18,
              color: Color(0xFF3A4A5C),
            ),
          ),
        ),
        Expanded(
          child: Center(
            child: Text(
              l10n.intelligentTravel,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: Color(0xFF1A2B3C),
              ),
            ),
          ),
        ),
        _buildLearningModeToggle(),
      ],
    );
  }

  Widget _buildHeroCard(AppLocalizations l10n, double cardOpacity) {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEAEFF6).withOpacity(cardOpacity.clamp(0.8, 1.0)),
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(
            color: Colors.white.withOpacity(0.85),
            offset: const Offset(-6, -6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFCDD5E0).withOpacity(0.5),
            offset: const Offset(6, 6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFD8DEE8).withOpacity(0.25),
            offset: const Offset(0, 2),
            blurRadius: 6,
            spreadRadius: 1,
          ),
        ],
      ),
      padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 24),
      child: Column(
        children: [
          Container(
            width: 100,
            height: 100,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  const Color(0xFFF2F5FA),
                  const Color(0xFFE4E9F2),
                ],
              ),
              border: Border.all(
                color: Colors.white.withOpacity(0.6),
                width: 3,
              ),
              boxShadow: [
                BoxShadow(
                  color: Colors.white.withOpacity(0.9),
                  offset: const Offset(-4, -4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFCCD3DF).withOpacity(0.55),
                  offset: const Offset(4, 4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFD0D8E4).withOpacity(0.3),
                  offset: const Offset(0, 2),
                  blurRadius: 4,
                  spreadRadius: 2,
                ),
              ],
            ),
            child: Center(
              child: Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF6B8AFF), Color(0xFF5B6FE6)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(18),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF5B7FFF).withOpacity(0.45),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                      spreadRadius: -2,
                    ),
                    BoxShadow(
                      color: const Color(0xFF5B7FFF).withOpacity(0.2),
                      blurRadius: 6,
                      offset: const Offset(0, 2),
                    ),
                  ],
                ),
                child: const Icon(Icons.luggage, size: 30, color: Colors.white),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            l10n.describeTravelNeeds,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: Color(0xFF1A2B3C),
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 10),
          Text(
            l10n.describeTravelNeedsDesc,
            style: const TextStyle(
              color: Color(0xFF8E9BB5),
              fontSize: 14,
              height: 1.5,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }

  Widget _buildSectionTitle(String title, Color barColor) {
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
            color: Color(0xFF1A2B3C),
          ),
        ),
      ],
    );
  }

  Widget _buildInputSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle(l10n.requirementDetails, const Color(0xFF5B7FFF)),
        const SizedBox(height: 14),
        Container(
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFEEF2F9), Color(0xFFE8EDF5)],
            ),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(
              color: Colors.white.withOpacity(0.5),
              width: 1.5,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.white.withOpacity(0.8),
                offset: const Offset(-5, -5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFCDD5E0).withOpacity(0.5),
                offset: const Offset(5, 5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFD5DCE6).withOpacity(0.2),
                offset: const Offset(0, 2),
                blurRadius: 4,
                spreadRadius: 1,
              ),
            ],
          ),
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              _buildNeumorphicInputField(
                controller: _textController,
                hintText: l10n.needsPlaceholder,
                icon: Icons.flight_takeoff,
                iconColor: const Color(0xFF5B7FFF),
                maxLines: 3,
              ),
              const SizedBox(height: 14),
              _buildNeumorphicInputField(
                controller: _preferencesController,
                hintText: l10n.personalPreference,
                icon: Icons.favorite,
                iconColor: const Color(0xFFFF6B8A),
                maxLines: 1,
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildNeumorphicInputField({
    required TextEditingController controller,
    required String hintText,
    required IconData icon,
    required Color iconColor,
    int maxLines = 1,
  }) {
    return Container(
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFF7F9FD), Color(0xFFF1F4FA)],
        ),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: Colors.white.withOpacity(0.6),
          width: 1,
        ),
        boxShadow: [
          const BoxShadow(
            color: Color(0x18C5CFDC),
            offset: Offset(3, 3),
            blurRadius: 8,
          ),
          BoxShadow(
            color: Colors.white.withOpacity(0.75),
            offset: const Offset(-3, -3),
            blurRadius: 8,
          ),
          const BoxShadow(
            color: Color(0x0AD0D8E4),
            offset: Offset(0, 1),
            blurRadius: 2,
            spreadRadius: 1,
          ),
        ],
      ),
      child: TextField(
        controller: controller,
        maxLines: maxLines,
        keyboardType: maxLines > 1 ? TextInputType.multiline : TextInputType.text,
        textInputAction: maxLines > 1 ? TextInputAction.newline : TextInputAction.done,
        smartQuotesType: SmartQuotesType.disabled,
        smartDashesType: SmartDashesType.disabled,
        onChanged: (_) {
          if (mounted) {
            setState(() {});
          }
        },
        decoration: InputDecoration(
          hintText: hintText,
          hintStyle: const TextStyle(color: Color(0xFFABB8CC), fontSize: 14),
          prefixIcon: Padding(
            padding: EdgeInsets.only(
                left: 14, right: 8, bottom: maxLines > 1 ? 40 : 0),
            child: Icon(icon, color: iconColor, size: 22),
          ),
          prefixIconConstraints: const BoxConstraints(minWidth: 44),
          suffixIcon: controller.text.isEmpty
              ? null
              : IconButton(
                  tooltip: AppLocalizations.of(context)!.clearInput,
                  icon: const Icon(Icons.clear_rounded, size: 18),
                  onPressed: () {
                    controller.clear();
                    if (mounted) {
                      setState(() {});
                    }
                  },
                ),
          border: InputBorder.none,
          contentPadding:
              const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        ),
      ),
    );
  }

  Widget _buildAttractionModeSection() {
    final l10n = AppLocalizations.of(context)!;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle(l10n.attractionRecommendMode, const Color(0xFF9B6FFF)),
        const SizedBox(height: 14),
        Row(
          children: [
            Expanded(
              child: _buildAttractionModeChip(
                icon: '🔍',
                label: l10n.exploratoryMode,
                subtitle: l10n.nicheAttractions,
                value: 'exploratory',
                themeColor: const Color(0xFF4ECDC4),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _buildAttractionModeChip(
                icon: '🛡️',
                label: l10n.conservativeMode,
                subtitle: l10n.basedOnPreference,
                value: 'conservative',
                themeColor: const Color(0xFF5B8DEF),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _buildAttractionModeChip(
                icon: '⚖️',
                label: l10n.standardMode,
                subtitle: l10n.officialRecommend,
                value: 'standard',
                themeColor: const Color(0xFF9B6FFF),
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildDaysSelector() {
    final l10n = AppLocalizations.of(context)!;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            _buildSectionTitle(l10n.travelDays, const Color(0xFFFFA726)),
            const Spacer(),
            Container(
              padding:
                  const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: const Color(0xFF5B7FFF),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Text(
                l10n.daysSuffix(_selectedDays),
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 13,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),
        Container(
          decoration: BoxDecoration(
            color: const Color(0xFFEDF2F8),
            borderRadius: BorderRadius.circular(20),
            boxShadow: _neumorphicShadow(intensity: 0.7),
          ),
          padding: const EdgeInsets.all(16),
          child: Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [1, 2, 3, 4, 5, 7].map((days) {
              final isSelected = _selectedDays == days;
              return GestureDetector(
                onTap: () => setState(() => _selectedDays = days),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  width: 72,
                  height: 80,
                  decoration: BoxDecoration(
                    gradient: isSelected
                        ? const LinearGradient(
                            colors: [Color(0xFF5B8EFF), Color(0xFF5B7FFF)],
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                          )
                        : null,
                    color: isSelected ? null : const Color(0xFFF3F6FB),
                    borderRadius: BorderRadius.circular(18),
                    boxShadow: isSelected
                        ? [
                            BoxShadow(
                              color: const Color(0xFF5B7FFF)
                                  .withOpacity(0.35),
                              blurRadius: 14,
                              offset: const Offset(0, 6),
                            ),
                          ]
                        : _neumorphicShadow(intensity: 0.4),
                  ),
                  child: Stack(
                    children: [
                      if (isSelected)
                        Positioned(
                          top: 4,
                          right: 4,
                          child: Container(
                            width: 10,
                            height: 10,
                            decoration: BoxDecoration(
                              color: Colors.white.withOpacity(0.7),
                              shape: BoxShape.circle,
                            ),
                          ),
                        ),
                      Center(
                        child: Text(
                          l10n.daysSuffix(days),
                          style: TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.bold,
                            color: isSelected
                                ? Colors.white
                                : const Color(0xFF6B7A8D),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              );
            }).toList(),
          ),
        ),
      ],
    );
  }

  Widget _buildPlanTypeHintBar() {
    final l10n = AppLocalizations.of(context)!;
    return GestureDetector(
      onTap: _showPlanTypeSelector,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(30),
          border: Border.all(
            color: const Color(0xFF5B7FFF).withOpacity(0.35),
            width: 1.5,
          ),
          color: const Color(0xFFF5F8FF),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
                Icons.auto_awesome, size: 18, color: Color(0xFF5B7FFF)),
            const SizedBox(width: 8),
            Text(
              _getPlanTypeLabel(l10n),
              style: const TextStyle(
                color: Color(0xFF5B7FFF),
                fontSize: 14,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGenerateButton(AppLocalizations l10n) {
    return GestureDetector(
      onTap: _isPlanning ? null : _createPlan,
      child: Container(
        height: 56,
        decoration: BoxDecoration(
          gradient: _isPlanning
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500],
                )
              : const LinearGradient(
                  colors: [Color(0xFF5B8EFF), Color(0xFF7C5BFF)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isPlanning
              ? []
              : [
                  BoxShadow(
                    color: const Color(0xFF5B7FFF).withOpacity(0.4),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (_isPlanning)
              const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  valueColor:
                      AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            else
              const Icon(
                  Icons.auto_awesome, color: Colors.white, size: 22),
            const SizedBox(width: 10),
            Text(
              _isPlanning ? l10n.generating : l10n.generateItinerary,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 17,
                fontWeight: FontWeight.bold,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildExamplesCard(AppLocalizations l10n) {
    final examples = [
      l10n.travelExample1,
      l10n.travelExample2,
      l10n.travelExample3,
    ];
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEDF2F8),
        borderRadius: BorderRadius.circular(20),
        boxShadow: _neumorphicShadow(intensity: 0.7),
      ),
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Text('💡', style: TextStyle(fontSize: 20)),
              const SizedBox(width: 8),
              Text(
                l10n.trySaying,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 15,
                  color: Color(0xFF1A2B3C),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          ...examples.map((example) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: GestureDetector(
                  onTap: () {
                    _textController.text =
                        example.replaceFirst('• ', '');
                  },
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(
                        horizontal: 16, vertical: 14),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF5F8FC),
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: [
                        BoxShadow(
                          color: const Color(0xFFD1D9E6)
                              .withOpacity(0.2),
                          offset: const Offset(2, 2),
                          blurRadius: 4,
                        ),
                      ],
                    ),
                    child: Text(
                      example,
                      style: const TextStyle(
                        color: Color(0xFF3A4A5C),
                        fontSize: 14,
                        height: 1.4,
                      ),
                    ),
                  ),
                ),
              )),
        ],
      ),
    );
  }

  Widget _buildVoiceFab() {
    return Container(
      width: 56,
      height: 56,
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF5B8EFF), Color(0xFF5B7FFF)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(18),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF5B7FFF).withOpacity(0.4),
            blurRadius: 14,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: const Icon(Icons.mic, color: Colors.white, size: 26),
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
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      AppLocalizations.of(context)!.recommendNearbyHotel,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      AppLocalizations.of(context)!.autoRecommendHotelDesc,
                      style: const TextStyle(fontSize: 14, color: Colors.grey),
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
  
  Widget _buildResultCard({
    required Widget child,
    EdgeInsetsGeometry? padding,
    EdgeInsetsGeometry? margin,
  }) {
    return LiquidGlassCard(
      borderRadius: 24,
      padding: padding ?? const EdgeInsets.all(20),
      margin: margin,
      width: double.infinity,
      child: child,
    );
  }

  Widget _buildResultSectionHeader(String title, Color barColor, {IconData? icon}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Row(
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
          if (icon != null) ...[
            Icon(icon, size: 20, color: barColor),
            const SizedBox(width: 6),
          ],
          Text(
            title,
            style: const TextStyle(
              fontSize: 17,
              fontWeight: FontWeight.w700,
              color: Color(0xFF1C1C1E),
              letterSpacing: 0.2,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildPlanResult() {
    final l10n = AppLocalizations.of(context)!;
    final title = _planResult?['title'] ?? '';
    final itinerary = _planResult?['itinerary'] as List? ?? [];
    final weather = _planResult?['weather_summary'];
    final planType = _planResult?['plan_type']?.toString();
    final explanation = _planResult?['explanation']?.toString();
    final tips = _planResult?['tips'] as List? ?? [];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // 标题卡片
        _buildResultCard(
          padding: const EdgeInsets.all(22),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title,
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: Color(0xFF1C1C1E),
                          ),
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            if (planType != null && planType.isNotEmpty)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
                                decoration: BoxDecoration(
                                  color: const Color(0xFF007AFF),
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: Text(
                                  planType,
                                  style: const TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    color: Colors.white,
                                  ),
                                ),
                              ),
                            if (weather != null) ...[
                              const SizedBox(width: 10),
                              Icon(Icons.wb_sunny_rounded, size: 16,
                                  color: const Color(0xFFE8A317)),
                              const SizedBox(width: 4),
                              Expanded(
                                child: Text(
                                  weather,
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: Color(0xFFE8A317),
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                              ),
                            ],
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  Container(
                    width: 48,
                    height: 48,
                    decoration: BoxDecoration(
                      color: const Color(0xFFF0F4FF),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: const Icon(Icons.calendar_month_rounded,
                        color: Color(0xFF007AFF), size: 24),
                  ),
                ],
              ),
              if (explanation != null && explanation.isNotEmpty) ...[
                const SizedBox(height: 14),
                Text(
                  explanation,
                  style: const TextStyle(
                    fontSize: 14,
                    color: Color(0xFF6B7C93),
                    height: 1.5,
                  ),
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: 24),

        // Dual-plan toggle (sunny/rainy)
        if (_sunnyPlan != null && _rainyPlan != null)
          _buildDualPlanToggle(),

        _buildTimelineView(),

        // 行程安排
        _buildResultSectionHeader(l10n.itinerarySchedule, const Color(0xFF007AFF)),
        ...itinerary.asMap().entries.map((entry) {
          final day = entry.value;
          return _buildDayItinerary(day as Map<String, dynamic>? ?? {});
        }),

        // 旅游小贴士
        if (tips.isNotEmpty) ...[
          const SizedBox(height: 20),
          _buildResultSectionHeader(l10n.travelTips, const Color(0xFFFF9500),
              icon: Icons.tips_and_updates_rounded),
          _buildResultCard(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: tips.asMap().entries.map((entry) {
                final tip = entry.value;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('•  ', style: TextStyle(
                          fontSize: 14, color: Color(0xFFFF9500), fontWeight: FontWeight.bold)),
                      Expanded(
                        child: Text(
                          tip.toString(),
                          style: const TextStyle(
                            fontSize: 14,
                            color: Color(0xFF425466),
                            height: 1.5,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              }).toList(),
            ),
          ),
        ],

        _buildMealRecommendations(),
      ],
    );
  }

  Widget _buildMealRecommendations() {
    final l10n = AppLocalizations.of(context)!;
    final crossDomain = _planResult?['cross_domain_linkage'] as Map<String, dynamic>?;
    final meals = (_planResult?['meal_spot_insertions'] as List?) ?? (crossDomain?['meal_insertions'] as List? ?? []);
    final balanceNotes = (_planResult?['travel_dining_balance_notes'] as List?) ?? (crossDomain?['balance_notes'] as List? ?? []);

    if (meals.isEmpty) return const SizedBox.shrink();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 20),
        _buildResultSectionHeader(l10n.diningRecommend, const Color(0xFFFF6B35),
            icon: Icons.restaurant_rounded),
        ...meals.map((meal) {
          final m = meal as Map<String, dynamic>? ?? {};
          final mealType = m['meal_type'] ?? 'lunch';
          final mealLabel = {'breakfast': l10n.breakfastLabel, 'lunch': l10n.lunchLabel, 'dinner': l10n.dinnerLabel}[mealType] ?? mealType;
          final mealIcon = {'breakfast': Icons.free_breakfast_rounded, 'lunch': Icons.lunch_dining_rounded, 'dinner': Icons.dinner_dining_rounded}[mealType] ?? Icons.restaurant_rounded;

          return _buildResultCard(
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.all(16),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 42,
                  height: 42,
                  decoration: BoxDecoration(
                    color: const Color(0xFFFFF3E0),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Icon(mealIcon, color: const Color(0xFFFF6B35), size: 22),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '$mealLabel：${m['restaurant_name'] ?? ''}',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF1C1C1E),
                        ),
                      ),
                      if (m['address'] != null) ...[
                        const SizedBox(height: 4),
                        Text(m['address'],
                            style: const TextStyle(fontSize: 12, color: Color(0xFF8E99A8))),
                      ],
                      if (m['reason'] != null) ...[
                        const SizedBox(height: 4),
                        Text(m['reason'],
                            style: const TextStyle(fontSize: 13, color: Color(0xFF6B7C93), height: 1.4)),
                      ],
                      if (m['estimated_cost'] != null) ...[
                        const SizedBox(height: 6),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: const Color(0xFFFFF3E0),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(
                            l10n.perPersonAbout(m['estimated_cost'].toString()),
                            style: const TextStyle(
                              fontSize: 12,
                              color: Color(0xFFE8870E),
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ),
          );
        }),
        if (balanceNotes.isNotEmpty) ...[
          const SizedBox(height: 8),
          _buildResultCard(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: balanceNotes.map((note) =>
                Padding(
                  padding: const EdgeInsets.only(bottom: 5),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('•  ', style: TextStyle(
                          color: Color(0xFFFF6B35), fontWeight: FontWeight.bold)),
                      Expanded(
                        child: Text(note.toString(),
                            style: const TextStyle(fontSize: 13, color: Color(0xFF425466), height: 1.4)),
                      ),
                    ],
                  ),
                ),
              ).toList(),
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
    final l10n = AppLocalizations.of(context)!;
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: _buildResultCard(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              l10n.dualPlanSwitch,
              style: const TextStyle(
                fontWeight: FontWeight.w700,
                fontSize: 15,
                color: Color(0xFF1C1C1E),
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _buildPlanToggleButton(
                    icon: Icons.wb_sunny_rounded,
                    label: l10n.sunnyPlan,
                    isActive: _activePlanView == 'sunny',
                    color: const Color(0xFFFF9500),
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
                    icon: Icons.umbrella_rounded,
                    label: l10n.rainyPlan,
                    isActive: _activePlanView == 'rainy',
                    color: const Color(0xFF007AFF),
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
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                decoration: BoxDecoration(
                  color: const Color(0xFFE3F0FF),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.info_outline_rounded,
                        size: 16, color: Color(0xFF007AFF)),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        l10n.rainyPlanNote,
                        style: const TextStyle(
                          fontSize: 12,
                          color: Color(0xFF425466),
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
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
        decoration: BoxDecoration(
          color: isActive
              ? color.withValues(alpha: 0.12)
              : const Color(0xFFF2F4F8),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: isActive ? color : const Color(0xFFDDE2EA),
            width: isActive ? 2 : 1,
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon,
                color: isActive ? color : const Color(0xFF8E99A8), size: 20),
            const SizedBox(width: 8),
            Text(
              label,
              style: TextStyle(
                color: isActive ? color : const Color(0xFF8E99A8),
                fontWeight: isActive ? FontWeight.w700 : FontWeight.w500,
                fontSize: 14,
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

    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Day header
          Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF5B9DF5), Color(0xFF007AFF)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(12),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF007AFF).withValues(alpha: 0.3),
                      blurRadius: 8,
                      offset: const Offset(0, 3),
                    ),
                  ],
                ),
                child: const Icon(Icons.auto_awesome_rounded,
                    color: Colors.white, size: 20),
              ),
              const SizedBox(width: 12),
              Text(
                dayTitle,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: Color(0xFF1C1C1E),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          // Activities with timeline
          ...activities.asMap().entries.map((entry) {
            final activity = entry.value as Map<String, dynamic>? ?? {};
            final isLast = entry.key == activities.length - 1;
            return _buildActivityItem(activity, isLast: isLast);
          }),
        ],
      ),
    );
  }
  
  IconData _getActivityIcon(String? title) {
    final t = (title ?? '').toLowerCase();
    if (t.contains('酒店') || t.contains('入住') || t.contains('hotel')) return Icons.hotel_rounded;
    if (t.contains('出发') || t.contains('路线') || t.contains('交通') || t.contains('车')) return Icons.navigation_rounded;
    if (t.contains('午餐') || t.contains('晚餐') || t.contains('早餐') || t.contains('餐') || t.contains('吃')) return Icons.restaurant_rounded;
    if (t.contains('购物') || t.contains('商场')) return Icons.shopping_bag_rounded;
    return Icons.calendar_today_rounded;
  }

  Widget _buildActivityItem(Map<String, dynamic> activity, {bool isLast = false}) {
    final time = activity['time']?.toString() ?? '';
    final title = activity['title']?.toString() ?? '';
    final description = activity['description']?.toString();
    final duration = activity['duration']?.toString();
    final l10n = AppLocalizations.of(context)!;
    final durationReason = activity['visit_duration_reason']?.toString();
    final durationSource = activity['visit_duration_source']?.toString();
    final confidenceRaw = activity['visit_duration_confidence'];
    final confidence = confidenceRaw is num ? confidenceRaw.toDouble() : null;
    final address = activity['address']?.toString();
    final ticketLink = activity['ticket_link']?.toString();
    final mapLink = activity['map_link']?.toString();
    final activityIcon = _getActivityIcon(title);

    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Timeline
          SizedBox(
            width: 32,
            child: Column(
              children: [
                Container(
                  width: 16,
                  height: 16,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: const Color(0xFFF0F4F8),
                    border: Border.all(
                        color: const Color(0xFF007AFF), width: 3),
                    boxShadow: [
                      BoxShadow(
                        color: const Color(0xFF007AFF).withValues(alpha: 0.25),
                        blurRadius: 6,
                        offset: const Offset(0, 2),
                      ),
                    ],
                  ),
                ),
                if (!isLast)
                  Expanded(
                    child: Container(
                      width: 2.5,
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.topCenter,
                          end: Alignment.bottomCenter,
                          colors: [
                            const Color(0xFF007AFF).withValues(alpha: 0.3),
                            const Color(0xFFD0DAEA).withValues(alpha: 0.5),
                          ],
                        ),
                        borderRadius: BorderRadius.circular(2),
                      ),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          // Card
          Expanded(
            child: LiquidGlassCard(
              borderRadius: 24,
              padding: const EdgeInsets.all(20),
              margin: const EdgeInsets.only(bottom: 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Time + duration + icon row
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 16, vertical: 8),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFF3D8BF5), Color(0xFF006AE6)],
                          ),
                          borderRadius: BorderRadius.circular(22),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF007AFF).withValues(alpha: 0.35),
                              blurRadius: 8,
                              offset: const Offset(0, 3),
                            ),
                          ],
                        ),
                        child: Text(
                          time,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                        ),
                      ),
                      if (duration != null) ...[
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: const Color(0xFFFFF8E8),
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(
                                color: const Color(0xFFFFE0A0), width: 1),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(Icons.schedule_rounded,
                                  size: 13, color: Color(0xFFE8A317)),
                              const SizedBox(width: 4),
                              Text(
                                duration,
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: Color(0xFFE8A317),
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                      const Spacer(),
                      Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: const Color(0xFFFFF3E0),
                          borderRadius: BorderRadius.circular(13),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFFE8A317).withValues(alpha: 0.15),
                              blurRadius: 8,
                              offset: const Offset(0, 3),
                            ),
                          ],
                        ),
                        child: Icon(activityIcon,
                            size: 20, color: const Color(0xFFE8A317)),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF1C1C1E),
                    ),
                  ),
                  if (description != null) ...[
                    const SizedBox(height: 8),
                    Text(
                      description,
                      style: const TextStyle(
                        fontSize: 14,
                        color: Color(0xFF6B7C93),
                        height: 1.5,
                      ),
                    ),
                  ],
                  if ((durationReason != null && durationReason.isNotEmpty) ||
                      (durationSource != null && durationSource.isNotEmpty) ||
                      confidence != null) ...[
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 12, vertical: 10),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF5F7FB),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            l10n.durationBasis(durationReason ?? l10n.modelAndRuleEstimate),
                            style: const TextStyle(
                              fontSize: 12,
                              color: Color(0xFF425466),
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            '${l10n.sourceLabel} ${_mapDurationSourceLabel(durationSource, l10n)}${confidence != null ? ' · ${l10n.confidenceLabel} ${(confidence * 100).clamp(0, 100).toStringAsFixed(0)}%' : ''}',
                            style: const TextStyle(
                              fontSize: 11,
                              color: Color(0xFF6B7C93),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  if (address != null || mapLink != null) ...[
                    const SizedBox(height: 12),
                    GestureDetector(
                      onTap: mapLink != null ? () => _openUrl(mapLink) : null,
                      child: Row(
                        children: [
                          const Icon(Icons.location_on_outlined,
                              size: 16, color: Color(0xFFE8870E)),
                          const SizedBox(width: 4),
                          Expanded(
                            child: Text(
                              address ?? l10n.viewMapLocation,
                              style: const TextStyle(
                                fontSize: 13,
                                color: Color(0xFFE8870E),
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ),
                          if (mapLink != null)
                            const Icon(Icons.chevron_right_rounded,
                                size: 20, color: Color(0xFFE8870E)),
                        ],
                      ),
                    ),
                  ],
                  if (ticketLink != null) ...[
                    const SizedBox(height: 8),
                    GestureDetector(
                      onTap: () => _openUrl(ticketLink),
                      child: Row(
                        children: [
                          const Icon(Icons.confirmation_number_outlined,
                              size: 16, color: Color(0xFF007AFF)),
                          const SizedBox(width: 4),
                          Text(
                            l10n.buyTicketsOnline,
                            style: const TextStyle(
                              fontSize: 13,
                              color: Color(0xFF007AFF),
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                          const Icon(Icons.chevron_right_rounded,
                              size: 20, color: Color(0xFF007AFF)),
                        ],
                      ),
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

  String _mapDurationSourceLabel(String? source, AppLocalizations l10n) {
    final value = (source ?? '').trim().toLowerCase();
    if (value.isEmpty) return l10n.ruleEstimate;
    if (value.contains('web')) return l10n.webSearchAndModel;
    if (value.contains('experience')) return l10n.modelEstimate;
    return source ?? l10n.ruleEstimate;
  }
  
  void _openUrl(String url) async {
    final l10n = AppLocalizations.of(context)!;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('${l10n.openLinkLabel}$url')),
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
                  final l10n = AppLocalizations.of(context)!;
                  final message = provider.isLearningMode 
                      ? l10n.learningModeEnabled 
                      : l10n.normalMode;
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
    
    final l10n = AppLocalizations.of(context)!;
    final isZh = Localizations.localeOf(context).languageCode == 'zh';
    
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.all(16),
          child: LiquidGlassCard(
            borderRadius: 24,
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.lightbulb_rounded,
                        color: Color(0xFFFFB300), size: 22),
                    const SizedBox(width: 10),
                    Text(
                      l10n.decisionTags,
                      style: const TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w700,
                        color: Color(0xFF1C1C1E),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: _learningInsights!.decisionTags.map((tagKey) {
                    final tagKeyStr = tagKey.toString();
                    final tag = TagLibrary.tags[tagKeyStr];
                    if (tag == null) return const SizedBox.shrink();

                    return GestureDetector(
                      onTap: () => _showTagExplanation(tag, isZh),
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 14, vertical: 8),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [Color(0xFF5B9DF5), Color(0xFF007AFF)],
                          ),
                          borderRadius: BorderRadius.circular(20),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF007AFF)
                                  .withValues(alpha: 0.25),
                              blurRadius: 8,
                              offset: const Offset(0, 3),
                            ),
                          ],
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(tag.icon,
                                style: const TextStyle(fontSize: 15)),
                            const SizedBox(width: 6),
                            Text(
                              tag.getName(isZh),
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: Colors.white,
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  }).toList(),
                ),
                if (_learningInsights!.keyFactors.isNotEmpty) ...[
                  const SizedBox(height: 16),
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
                  Text(
                    l10n.keyConsiderations,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF1C1C1E),
                    ),
                  ),
                  const SizedBox(height: 10),
                  ..._learningInsights!.keyFactors.entries.map((entry) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.check_circle_rounded,
                              size: 17, color: Color(0xFF34C759)),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              '${entry.key}：${entry.value}',
                              style: const TextStyle(
                                fontSize: 14,
                                color: Color(0xFF2C3E50),
                                height: 1.5,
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
        _buildReasoningStepsSection(isZh, l10n),
        _buildSaveTemplateButton(),
      ],
    );
  }
  
  Widget _buildReasoningStepsSection(bool isZh, AppLocalizations l10n) {
    if (_learningInsights == null) return const SizedBox.shrink();

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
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
                  colors: [Color(0xFF5B9DF5), Color(0xFF007AFF)],
                ),
                borderRadius: BorderRadius.circular(10),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF007AFF).withValues(alpha: 0.3),
                    blurRadius: 8,
                    offset: const Offset(0, 3),
                  ),
                ],
              ),
              child: const Icon(Icons.psychology_rounded,
                  color: Colors.white, size: 20),
            ),
            title: Text(
              l10n.viewPlanThinking,
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: Color(0xFF1C1C1E),
              ),
            ),
            children: [
              ..._learningInsights!.reasoningSteps.asMap().entries.map((entry) {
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
                            colors: [Color(0xFF5B9DF5), Color(0xFF007AFF)],
                          ),
                          borderRadius: BorderRadius.circular(9),
                          boxShadow: [
                            BoxShadow(
                              color: const Color(0xFF007AFF).withValues(alpha: 0.25),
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
                        size: 20, color: Color(0xFFFF9500)),
                    const SizedBox(width: 8),
                    Text(
                      l10n.alternativePlan,
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 15,
                        color: Color(0xFF1C1C1E),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                ..._learningInsights!.alternatives.map((alt) {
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
                            alt,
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
    final l10n = AppLocalizations.of(context)!;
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
            child: Text(l10n.gotIt),
          ),
        ],
      ),
    );
  }
  
  Widget _buildSaveTemplateButton() {
    if (_planResult == null) return const SizedBox.shrink();

    final l10n = AppLocalizations.of(context)!;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: GestureDetector(
        onTap: _saveAsTemplate,
        child: LiquidGlassCard(
          borderRadius: 22,
          padding: const EdgeInsets.symmetric(vertical: 14),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.bookmark_add_rounded,
                  size: 20, color: Color(0xFF007AFF)),
              const SizedBox(width: 10),
              Text(
                l10n.saveAsTemplate,
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF007AFF),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
  
  Future<void> _saveAsTemplate() async {
    final l10n = AppLocalizations.of(context)!;
    final controller = TextEditingController();
    
    final result = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.saveTemplate),
        content: TextField(
          controller: controller,
          decoration: InputDecoration(
            hintText: l10n.egTemplateName,
            labelText: l10n.templateNameLabel,
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(l10n.cancel),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, controller.text),
            child: Text(l10n.save),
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
          SnackBar(content: Text(l10n.templateSaved)),
        );
      }
    }
  }
  
  String _getPlanTypeLabel(AppLocalizations l10n) {
    switch (_selectedPlanType) {
      case 'sunny':
        return l10n.planSunnyOnly;
      case 'rainy':
        return l10n.planRainyOnly;
      case 'both':
        return l10n.planDual;
      case 'auto':
      default:
        return l10n.planSmartRecommend;
    }
  }
  
  Widget _buildAttractionModeChip({
    required String icon,
    required String label,
    required String subtitle,
    required String value,
    required Color themeColor,
  }) {
    final isSelected = _attractionMode == value;
    final selectedBg = Color.lerp(themeColor, Colors.white, 0.88)!;
    final selectedIconBg = Color.lerp(themeColor, Colors.white, 0.82)!;
    final selectedTextColor = Color.lerp(themeColor, Colors.black, 0.35)!;

    return GestureDetector(
      onTap: () {
        setState(() {
          _attractionMode = value;
        });
      },
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
        decoration: BoxDecoration(
          color: isSelected ? selectedBg : const Color(0xFFEDF2F8),
          borderRadius: BorderRadius.circular(18),
          border: isSelected
              ? Border.all(
                  color: themeColor.withOpacity(0.45), width: 1.8)
              : null,
          boxShadow: isSelected
              ? [
                  BoxShadow(
                    color: themeColor.withOpacity(0.18),
                    blurRadius: 14,
                    offset: const Offset(0, 5),
                    spreadRadius: -1,
                  ),
                  BoxShadow(
                    color: themeColor.withOpacity(0.08),
                    blurRadius: 4,
                    offset: const Offset(0, 1),
                  ),
                ]
              : _neumorphicShadow(intensity: 0.5),
        ),
        child: Column(
          children: [
            Container(
              width: 46,
              height: 46,
              decoration: BoxDecoration(
                color: isSelected ? selectedIconBg : const Color(0xFFF3F6FB),
                borderRadius: BorderRadius.circular(14),
                boxShadow: isSelected
                    ? [
                        BoxShadow(
                          color: themeColor.withOpacity(0.12),
                          blurRadius: 6,
                          offset: const Offset(0, 2),
                        ),
                      ]
                    : null,
              ),
              child: Center(
                child: Text(icon, style: const TextStyle(fontSize: 22)),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              label,
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.bold,
                color: isSelected
                    ? selectedTextColor
                    : const Color(0xFF3A4A5C),
              ),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 3),
            Text(
              subtitle,
              style: TextStyle(
                fontSize: 11,
                color: isSelected
                    ? themeColor
                    : const Color(0xFF9AA8B8),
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
    final l10n = AppLocalizations.of(context)!;
    final attractions = _collectAttractionMapPoints(l10n);
    final restaurants = _collectRestaurantMapPoints(l10n);
    final mapConfig = _planResult?['map_config'];

    if (attractions.isEmpty && restaurants.isEmpty) {
      return const SizedBox.shrink();
    }

    final selectedAttraction = _selectedMapPointKey == 'all'
        ? null
        : attractions.cast<Map<String, dynamic>?>().firstWhere(
              (item) => item?['key'] == _selectedMapPointKey,
              orElse: () => null,
            );

    final displayRestaurants = _showMealMarkersOnMap ? restaurants : <Map<String, dynamic>>[];
    final pointsForCenter = [
      ...attractions.cast<Map<String, dynamic>>(),
      ...displayRestaurants.cast<Map<String, dynamic>>(),
    ];

    // 获取地图中心点
    double? centerLat;
    double? centerLng;
    if (selectedAttraction != null) {
      centerLat = _toDouble(selectedAttraction['lat']);
      centerLng = _toDouble(selectedAttraction['lng']);
    }

    if (mapConfig != null && mapConfig is Map) {
      final center = mapConfig['center'];
      if (center != null && center is Map) {
        centerLat ??= _toDouble(center['latitude']);
        centerLng ??= _toDouble(center['longitude']);
      }
    }

    // 如果没有中心点，尝试从点位列表获取
    if (centerLat == null || centerLng == null) {
      if (pointsForCenter.isNotEmpty) {
        centerLat = _toDouble(pointsForCenter.first['lat']);
        centerLng = _toDouble(pointsForCenter.first['lng']);
      }
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Icon(Icons.place, color: Colors.blue),
            const SizedBox(width: 8),
            Text(
              l10n.itineraryMap,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const Spacer(),
            Text(
              '${l10n.attractionLabel2} ${attractions.length} · ${l10n.restaurantLabel} ${restaurants.length}',
              style: TextStyle(color: Colors.grey.shade600, fontSize: 14),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            ChoiceChip(
              label: Text(l10n.allPoints),
              selected: _selectedMapPointKey == 'all',
              onSelected: (_) {
                setState(() {
                  _selectedMapPointKey = 'all';
                });
              },
            ),
            ...attractions.take(8).map((item) {
              final point = item as Map<String, dynamic>;
              final label = point['name']?.toString() ?? l10n.attractionLabel2;
              final key = point['key']?.toString() ?? '';
              return ChoiceChip(
                label: Text(label, overflow: TextOverflow.ellipsis),
                selected: _selectedMapPointKey == key,
                onSelected: (_) {
                  setState(() {
                    _selectedMapPointKey = key;
                  });
                },
              );
            }),
          ],
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            Switch(
              value: _showMealMarkersOnMap,
              onChanged: (value) {
                setState(() {
                  _showMealMarkersOnMap = value;
                });
              },
            ),
            Text(l10n.mapShowRestaurantMarkers),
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
            child: _supportsEmbeddedWebView()
                ? AMapWidget(
                    centerLat: centerLat,
                    centerLng: centerLng,
                    zoom: _selectedMapPointKey == 'all' ? 12 : 14,
                    markers: _buildMapMarkers(
                      attractions.cast<Map<String, dynamic>>(),
                      displayRestaurants.cast<Map<String, dynamic>>(),
                      l10n,
                    ),
                  )
                : Image.network(
                    _buildStaticMapUrl(
                      centerLat,
                      centerLng,
                      attractions.cast<Map<String, dynamic>>(),
                      displayRestaurants.cast<Map<String, dynamic>>(),
                      _selectedMapPointKey,
                    ),
                    fit: BoxFit.cover,
                    errorBuilder: (context, error, stackTrace) {
                      return Container(
                        color: Colors.grey.shade100,
                        child: Center(
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(Icons.map, size: 48, color: Colors.grey.shade400),
                              const SizedBox(height: 8),
                              Text(
                                l10n.mapLoadFailed,
                                style: TextStyle(color: Colors.grey.shade600),
                              ),
                              const SizedBox(height: 10),
                              OutlinedButton.icon(
                                onPressed: () {
                                  _openMapInBrowser(
                                    centerLat!,
                                    centerLng!,
                                    attractions.cast<Map<String, dynamic>>(),
                                    displayRestaurants.cast<Map<String, dynamic>>(),
                                    _selectedMapPointKey,
                                  );
                                },
                                icon: const Icon(Icons.open_in_browser, size: 16),
                                label: Text(l10n.openMapInBrowser),
                              ),
                            ],
                          ),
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
          _buildRouteRecommendation(_planResult?['attractions'] as List? ?? [], l10n),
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
              final name = attrMap['name']?.toString() ?? l10n.unknownAttraction;
              final address = attrMap['address']?.toString();
              final visitTime = attrMap['visit_time']?.toString();
              final rating = attrMap['rating']?.toString();
              final socialHeat = attrMap['social_heat_score'];
              final hotComment = attrMap['hot_comment']?.toString();
              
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
                    if ((rating ?? '').isNotEmpty || socialHeat != null) ...[
                      const SizedBox(height: 4),
                      Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        children: [
                          if ((rating ?? '').isNotEmpty)
                            Text(
                              '${l10n.ratingLabel} $rating',
                              style: TextStyle(fontSize: 12, color: Colors.amber.shade800),
                            ),
                          if (socialHeat != null)
                            Text(
                              '${l10n.xiaohongshuPopularity} ${socialHeat.toString()}',
                              style: TextStyle(fontSize: 12, color: Colors.pink.shade700),
                            ),
                        ],
                      ),
                    ],
                    if (hotComment != null && hotComment.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text(
                        hotComment,
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                      ),
                    ],
                  ],
                ),
              );
            },
          ),
        ),
        if (restaurants.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: Colors.orange.shade200),
            ),
            child: ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: restaurants.length,
              separatorBuilder: (context, index) => Divider(height: 1, color: Colors.orange.shade100),
              itemBuilder: (context, index) {
                final item = restaurants[index] as Map<String, dynamic>? ?? {};
                return ListTile(
                  leading: const Text('🍜', style: TextStyle(fontSize: 24)),
                  title: Text(item['name']?.toString() ?? l10n.recommendedRestaurants),
                  subtitle: Text(item['address']?.toString() ?? ''),
                );
              },
            ),
          ),
        ],
        if (!_supportsEmbeddedWebView()) ...[
          const SizedBox(height: 8),
          Align(
            alignment: Alignment.centerRight,
            child: TextButton.icon(
              onPressed: () {
                _openMapInBrowser(
                  centerLat!,
                  centerLng!,
                  attractions.cast<Map<String, dynamic>>(),
                  displayRestaurants.cast<Map<String, dynamic>>(),
                  _selectedMapPointKey,
                );
              },
              icon: const Icon(Icons.open_in_browser, size: 16),
              label: Text(l10n.viewFullMapInBrowser),
            ),
          ),
        ],
        const SizedBox(height: 16),
      ],
    );
  }

  List<Map<String, dynamic>> _collectAttractionMapPoints(AppLocalizations l10n) {
    final List<Map<String, dynamic>> points = [];
    final seen = <String>{};

    final attractions = _planResult?['attractions'] as List? ?? [];
    for (int i = 0; i < attractions.length; i++) {
      final attr = attractions[i] as Map<String, dynamic>? ?? {};
      final location = attr['location'];
      if (location is! Map) continue;
      final lat = _toDouble(location['latitude']);
      final lng = _toDouble(location['longitude']);
      if (lat == null || lng == null) continue;
      final name = attr['name']?.toString() ?? l10n.attractionN(i + 1);
      final key = 'attr_$i';
      points.add({
        'key': key,
        'name': name,
        'lat': lat,
        'lng': lng,
        'address': attr['address']?.toString() ?? '',
        'visit_time': attr['visit_time']?.toString() ?? '',
        'type': attr['type']?.toString() ?? '',
      });
      seen.add('$name:${lat.toStringAsFixed(5)},${lng.toStringAsFixed(5)}');
    }

    final itinerary = _planResult?['itinerary'] as List? ?? [];
    for (final day in itinerary) {
      if (day is! Map) continue;
      final activities = day['activities'] as List? ?? [];
      for (final act in activities) {
        if (act is! Map) continue;
        final coords = act['location_coords'];
        if (coords is! Map) continue;
        final lat = _toDouble(coords['latitude']);
        final lng = _toDouble(coords['longitude']);
        if (lat == null || lng == null) continue;
        final name = act['title']?.toString() ?? l10n.itineraryPoints;
        final sign = '$name:${lat.toStringAsFixed(5)},${lng.toStringAsFixed(5)}';
        if (seen.contains(sign)) continue;
        points.add({
          'key': 'itinerary_${points.length}',
          'name': name,
          'lat': lat,
          'lng': lng,
          'address': act['location']?.toString() ?? '',
          'visit_time': act['time']?.toString() ?? '',
          'type': 'itinerary',
        });
        seen.add(sign);
      }
    }

    return points;
  }

  List<Map<String, dynamic>> _collectRestaurantMapPoints(AppLocalizations l10n) {
    final List<Map<String, dynamic>> points = [];
    final meals = _planResult?['meal_spot_insertions'] as List? ?? [];
    for (int i = 0; i < meals.length; i++) {
      final item = meals[i] as Map<String, dynamic>? ?? {};
      final location = item['location'];
      if (location is! Map) continue;
      final lat = _toDouble(location['latitude']);
      final lng = _toDouble(location['longitude']);
      if (lat == null || lng == null) continue;
      points.add({
        'key': 'meal_$i',
        'name': item['restaurant_name']?.toString() ?? l10n.recommendedRestaurants,
        'lat': lat,
        'lng': lng,
        'address': item['address']?.toString() ?? '',
        'type': 'restaurant',
      });
    }
    return points;
  }

  List<MapMarker> _buildMapMarkers(
    List<Map<String, dynamic>> attractions,
    List<Map<String, dynamic>> restaurants,
    AppLocalizations l10n,
  ) {
    final markers = <MapMarker>[];
    for (int i = 0; i < attractions.length; i++) {
      final item = attractions[i];
      final lat = _toDouble(item['lat']);
      final lng = _toDouble(item['lng']);
      if (lat == null || lng == null) continue;
      markers.add(
        MapMarker(
          lat: lat,
          lng: lng,
          title: item['name']?.toString() ?? l10n.attractionLabel2,
          order: i + 1,
        ),
      );
    }

    for (final item in restaurants) {
      final lat = _toDouble(item['lat']);
      final lng = _toDouble(item['lng']);
      if (lat == null || lng == null) continue;
      markers.add(
        MapMarker(
          lat: lat,
          lng: lng,
          title: '${l10n.restaurantPrefix}${item['name']?.toString() ?? l10n.recommendedRestaurants}',
        ),
      );
    }
    return markers;
  }

  bool _supportsEmbeddedWebView() {
    if (kIsWeb) return false;
    return defaultTargetPlatform == TargetPlatform.android ||
        defaultTargetPlatform == TargetPlatform.iOS ||
      defaultTargetPlatform == TargetPlatform.macOS ||
      defaultTargetPlatform == TargetPlatform.windows;
  }

  Future<void> _openMapInBrowser(
    double centerLat,
    double centerLng,
    List<Map<String, dynamic>> attractions,
    List<Map<String, dynamic>> restaurants,
    String selectedAttractionKey,
  ) async {
    final mapUrl = _buildStaticMapUrl(
      centerLat,
      centerLng,
      attractions,
      restaurants,
      selectedAttractionKey,
    );
    final uri = Uri.tryParse(mapUrl);
    if (uri == null) return;
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  /// 生成高德地图静态图片URL
  String _buildStaticMapUrl(
    double lat,
    double lng,
    List<Map<String, dynamic>> attractions,
    List<Map<String, dynamic>> restaurants,
    String selectedAttractionKey,
  ) {
    // 使用高德地图静态图API
    // 文档: https://lbs.amap.com/api/webservice/guide/api/staticmaps
    final apiKey = '476f2a1254a75e35740c3551683deddb';
    
    // 构建标记点参数 - 每个标记都需要单独的标签
    List<String> markerList = [];
    for (int i = 0; i < attractions.length && i < 20; i++) {
      final attr = attractions[i];
      final attrLng = _toDouble(attr['lng']);
      final attrLat = _toDouble(attr['lat']);
      if (attrLng == null || attrLat == null) continue;
      final label = selectedAttractionKey == attr['key'] ? '★' : '${i + 1}';
      markerList.add('mid,0x2E86DE,$label:$attrLng,$attrLat');
    }
    for (int i = 0; i < restaurants.length && i < 20; i++) {
      final meal = restaurants[i];
      final mealLng = _toDouble(meal['lng']);
      final mealLat = _toDouble(meal['lat']);
      if (mealLng == null || mealLat == null) continue;
      markerList.add('small,0xFF6B35,R:$mealLng,$mealLat');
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
    
    return url;
  }
  
  /// AI路线推荐组件
  Widget _buildRouteRecommendation(List attractions, AppLocalizations l10n) {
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
                Text(
                  '🤖 ${l10n.aiRecommendedRoute}',
                  style: const TextStyle(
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
              final name = attr['name']?.toString() ?? l10n.attractionN(index + 1);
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
                            _getRouteTime(routeInfo, index, l10n),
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
                    _getRouteSummary(routeInfo, attractions.length, l10n),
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
  String _getRouteTime(dynamic routeInfo, int fromIndex, AppLocalizations l10n) {
    final defaultRoute = '🚶 ${l10n.walkingLabel} · ${l10n.aboutLabel}15${l10n.minutesLabel}';
    if (routeInfo == null || routeInfo is! Map) {
      return defaultRoute;
    }
    
    final routes = routeInfo['routes'] as List?;
    if (routes == null || routes.isEmpty) {
      return defaultRoute;
    }
    
    for (var route in routes) {
      if (route is Map) {
        final from = route['from_index'];
        if (from == fromIndex || from == fromIndex + 1) {
          final transportMode = route['transport_mode'];
          String icon = '🚶';
          String modeName = l10n.walkingLabel;
          String description = '';
          
          if (transportMode != null && transportMode is Map) {
            icon = transportMode['icon']?.toString() ?? '🚶';
            modeName = transportMode['name']?.toString() ?? l10n.walkingLabel;
            description = transportMode['description']?.toString() ?? '';
          }
          
          final duration = route['duration'];
          final distance = route['distance'];
          
          if (duration != null && distance != null) {
            final minutes = (duration is int ? duration : int.tryParse(duration.toString()) ?? 0) ~/ 60;
            final km = ((distance is int ? distance : int.tryParse(distance.toString()) ?? 0) / 1000).toStringAsFixed(1);
            
            if (description.isNotEmpty) {
              return '$icon $modeName · ${km}km · $description';
            } else {
              return '$icon $modeName · ${km}km · ${l10n.aboutLabel}$minutes${l10n.minutesLabel}';
            }
          }
        }
      }
    }
    
    return defaultRoute;
  }
  
  /// 获取路线总结
  String _getRouteSummary(dynamic routeInfo, int attractionCount, AppLocalizations l10n) {
    if (routeInfo == null || routeInfo is! Map) {
      return l10n.aiRouteNote;
    }
    
    final totalDistance = routeInfo['total_distance'];
    final totalDuration = routeInfo['total_duration'];
    final routes = routeInfo['routes'] as List?;
    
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
      
      List<String> transportDesc = [];
      if (walkCount > 0) transportDesc.add(l10n.walkSegments(walkCount));
      if (transitCount > 0) transportDesc.add(l10n.transitSegments(transitCount));
      if (taxiCount > 0) transportDesc.add(l10n.taxiSegments(taxiCount));
      
      String transportInfo = transportDesc.isNotEmpty ? '（${transportDesc.join('、')}）' : '';
      
      return l10n.aiRouteDetail(km, hours) + transportInfo;
    }
    
    return l10n.aiRouteNote;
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
    final l10n = AppLocalizations.of(context)!;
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
                Text(
                  l10n.realTimeWeather,
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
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
                    l10n.windLevel(windPower),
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
    final l10n = AppLocalizations.of(context)!;
    if (_weatherForecast == null) return const SizedBox.shrink();

    final rainProb = _weatherForecast!['overall_rain_probability'] ?? 0;
    final recommendation = _weatherForecast!['recommendation'] ?? '';
    final forecastDays = _weatherForecast!['forecast_days'] as List? ?? [];
    final iconColor = rainProb > 60
        ? const Color(0xFF007AFF)
        : const Color(0xFFFF9500);
    final probColor = rainProb > 60
        ? const Color(0xFF007AFF)
        : (rainProb > 40 ? const Color(0xFFFF9500) : const Color(0xFF34C759));

    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: LiquidGlassCard(
        borderRadius: 24,
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  rainProb > 60
                      ? Icons.umbrella_rounded
                      : Icons.wb_sunny_rounded,
                  color: iconColor,
                  size: 22,
                ),
                const SizedBox(width: 10),
                Text(
                  l10n.weatherForecast,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF1C1C1E),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Text(
                  l10n.rainProbability,
                  style: const TextStyle(
                    fontSize: 14,
                    color: Color(0xFF6B7C93),
                  ),
                ),
                Text(
                  '$rainProb%',
                  style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.w800,
                    color: probColor,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(
                color: const Color(0xFFE8F5E9).withValues(alpha: 0.6),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: const Color(0xFFC8E6C9).withValues(alpha: 0.5),
                ),
              ),
              child: Text(
                recommendation,
                style: const TextStyle(
                  fontSize: 14,
                  color: Color(0xFF2E7D32),
                  height: 1.5,
                ),
              ),
            ),
            if (forecastDays.isNotEmpty) ...[
              const SizedBox(height: 16),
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
              const SizedBox(height: 12),
              ...forecastDays.asMap().entries.map((entry) {
                final day = entry.value as Map<String, dynamic>? ?? {};
                final dayRainProb = day['rain_probability'];
                int rainProbInt = 0;
                if (dayRainProb is int) {
                  rainProbInt = dayRainProb;
                } else if (dayRainProb is String) {
                  rainProbInt = int.tryParse(dayRainProb) ?? 0;
                }

                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: 5),
                  child: Row(
                    children: [
                      Expanded(
                        flex: 3,
                        child: Text(
                          day['date']?.toString() ?? '',
                          style: const TextStyle(
                            fontSize: 13,
                            color: Color(0xFF425466),
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                      Expanded(
                        flex: 2,
                        child: Text(
                          day['weather_type']?.toString() ?? '',
                          style: const TextStyle(
                            fontSize: 13,
                            color: Color(0xFF425466),
                          ),
                          textAlign: TextAlign.center,
                        ),
                      ),
                      Expanded(
                        flex: 3,
                        child: Text(
                          day['temperature_range']?.toString() ?? '',
                          style: const TextStyle(
                            fontSize: 13,
                            color: Color(0xFF425466),
                          ),
                          textAlign: TextAlign.center,
                        ),
                      ),
                      SizedBox(
                        width: 40,
                        child: Text(
                          '$rainProbInt%',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: rainProbInt > 50
                                ? const Color(0xFF007AFF)
                                : const Color(0xFF8E99A8),
                          ),
                          textAlign: TextAlign.end,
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

