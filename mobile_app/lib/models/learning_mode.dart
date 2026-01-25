import 'package:flutter/material.dart';

/// 决策标签模型
class DecisionTag {
  final String key;
  final String icon;
  final String nameZh;
  final String nameEn;
  final String descriptionZh;
  final String descriptionEn;

  DecisionTag({
    required this.key,
    required this.icon,
    required this.nameZh,
    required this.nameEn,
    required this.descriptionZh,
    required this.descriptionEn,
  });

  String getName(bool isZh) => isZh ? nameZh : nameEn;
  String getDescription(bool isZh) => isZh ? descriptionZh : descriptionEn;
}

/// 标签库
class TagLibrary {
  static final Map<String, DecisionTag> tags = {
    'family_friendly': DecisionTag(
      key: 'family_friendly',
      icon: '🎯',
      nameZh: '亲子友好',
      nameEn: 'Family Friendly',
      descriptionZh: '筛选了儿童设施完善、互动性强、安全度高的景点',
      descriptionEn: 'Selected child-friendly attractions with high safety',
    ),
    'weather_aware': DecisionTag(
      key: 'weather_aware',
      icon: '⛈️',
      nameZh: '天气规避',
      nameEn: 'Weather Aware',
      descriptionZh: '根据实时天气调整行程，雨天优先安排室内活动',
      descriptionEn: 'Adjusted itinerary based on weather forecast',
    ),
    'low_intensity': DecisionTag(
      key: 'low_intensity',
      icon: '🚶',
      nameZh: '低强度',
      nameEn: 'Low Intensity',
      descriptionZh: '控制游览强度，预留充足休息时间，适合休闲游',
      descriptionEn: 'Controlled intensity with ample rest time',
    ),
    'food_focused': DecisionTag(
      key: 'food_focused',
      icon: '🍜',
      nameZh: '美食导向',
      nameEn: 'Food Focused',
      descriptionZh: '规划美食路线，推荐当地特色餐厅和小吃',
      descriptionEn: 'Planned food route with local specialties',
    ),
    'culture_rich': DecisionTag(
      key: 'culture_rich',
      icon: '🏛️',
      nameZh: '文化深度',
      nameEn: 'Culture Rich',
      descriptionZh: '深度游览历史文化景点，了解当地文化底蕴',
      descriptionEn: 'Deep cultural exploration of historical sites',
    ),
    'nature_oriented': DecisionTag(
      key: 'nature_oriented',
      icon: '🌳',
      nameZh: '自然风光',
      nameEn: 'Nature Oriented',
      descriptionZh: '优先选择自然景观、山水风光和公园',
      descriptionEn: 'Prioritize natural landscapes and scenic spots',
    ),
    'photo_spot': DecisionTag(
      key: 'photo_spot',
      icon: '📸',
      nameZh: '打卡圣地',
      nameEn: 'Photo Spot',
      descriptionZh: '选择网红景点和适合拍照的热门地点',
      descriptionEn: 'Selected popular Instagram-worthy locations',
    ),
    'budget_friendly': DecisionTag(
      key: 'budget_friendly',
      icon: '💰',
      nameZh: '经济实惠',
      nameEn: 'Budget Friendly',
      descriptionZh: '优先推荐性价比高的景点和餐厅',
      descriptionEn: 'Cost-effective attractions and restaurants',
    ),
    'time_efficient': DecisionTag(
      key: 'time_efficient',
      icon: '⏱️',
      nameZh: '时间高效',
      nameEn: 'Time Efficient',
      descriptionZh: '优化路线规划，减少交通时间，提高游览效率',
      descriptionEn: 'Optimized route to minimize travel time',
    ),
    'elderly_friendly': DecisionTag(
      key: 'elderly_friendly',
      icon: '👴',
      nameZh: '长辈友好',
      nameEn: 'Elderly Friendly',
      descriptionZh: '考虑无障碍设施、休息点和步行距离',
      descriptionEn: 'Accessible facilities and shorter walking distances',
    ),
    'indoor_option': DecisionTag(
      key: 'indoor_option',
      icon: '🏠',
      nameZh: '室内备选',
      nameEn: 'Indoor Option',
      descriptionZh: '提供室内活动备选方案，应对恶劣天气',
      descriptionEn: 'Indoor alternatives for bad weather',
    ),
    'allergy_safe': DecisionTag(
      key: 'allergy_safe',
      icon: '⚠️',
      nameZh: '过敏安全',
      nameEn: 'Allergy Safe',
      descriptionZh: '避开可能含有过敏原的食物和场所',
      descriptionEn: 'Avoiding potential allergens in recommendations',
    ),
    'health_conscious': DecisionTag(
      key: 'health_conscious',
      icon: '💚',
      nameZh: '健康意识',
      nameEn: 'Health Conscious',
      descriptionZh: '优先推荐低油低盐、少糖的健康菜品',
      descriptionEn: 'Prioritize low-oil, low-salt, and low-sugar dishes',
    ),
    'low_calorie': DecisionTag(
      key: 'low_calorie',
      icon: '🥗',
      nameZh: '低卡路里',
      nameEn: 'Low Calorie',
      descriptionZh: '选择低脂、清蒸、凉拌等低热量烹饪方式',
      descriptionEn: 'Selected low-fat and low-calorie cooking methods',
    ),
    'protein_rich': DecisionTag(
      key: 'protein_rich',
      icon: '🥩',
      nameZh: '富含蛋白',
      nameEn: 'Protein Rich',
      descriptionZh: '推荐高蛋白食材，如鱼肉、鸡胸、豆制品',
      descriptionEn: 'Recommended high-protein foods like fish and chicken',
    ),
    'vegetarian_friendly': DecisionTag(
      key: 'vegetarian_friendly',
      icon: '🌱',
      nameZh: '素食友好',
      nameEn: 'Vegetarian Friendly',
      descriptionZh: '筛选纯素或蛋奶素菜品，无肉类成分',
      descriptionEn: 'Filtered vegan and vegetarian dishes',
    ),
    'nutrition_balanced': DecisionTag(
      key: 'nutrition_balanced',
      icon: '⚖️',
      nameZh: '营养均衡',
      nameEn: 'Nutrition Balanced',
      descriptionZh: '荤素搭配合理，营养全面',
      descriptionEn: 'Well-balanced nutrition with variety',
    ),
  };
}

/// 学习模式洞察
class LearningInsights {
  final List<String> decisionTags;
  final List<String> reasoningSteps;
  final Map<String, String> keyFactors;
  final List<String> alternatives;

  LearningInsights({
    required this.decisionTags,
    required this.reasoningSteps,
    required this.keyFactors,
    required this.alternatives,
  });

  factory LearningInsights.fromJson(Map<String, dynamic> json) {
    return LearningInsights(
      decisionTags: List<String>.from(json['decision_tags'] ?? []),
      reasoningSteps: List<String>.from(json['reasoning_steps'] ?? []),
      keyFactors: Map<String, String>.from(json['key_factors'] ?? {}),
      alternatives: List<String>.from(json['alternatives'] ?? []),
    );
  }
}

/// 方案模板
class PlanTemplate {
  final int id;
  final String templateName;
  final String templateType;
  final Map<String, dynamic> parameters;
  final List<String> decisionTags;
  final String planSummary;
  final int useCount;
  final DateTime? lastUsedAt;
  final DateTime createdAt;

  PlanTemplate({
    required this.id,
    required this.templateName,
    required this.templateType,
    required this.parameters,
    required this.decisionTags,
    required this.planSummary,
    required this.useCount,
    this.lastUsedAt,
    required this.createdAt,
  });

  factory PlanTemplate.fromJson(Map<String, dynamic> json) {
    return PlanTemplate(
      id: json['id'],
      templateName: json['template_name'],
      templateType: json['template_type'],
      parameters: Map<String, dynamic>.from(json['parameters'] ?? {}),
      decisionTags: List<String>.from(json['decision_tags'] ?? []),
      planSummary: json['plan_summary'] ?? '',
      useCount: json['use_count'] ?? 0,
      lastUsedAt: json['last_used_at'] != null 
          ? DateTime.parse(json['last_used_at']) 
          : null,
      createdAt: DateTime.parse(json['created_at']),
    );
  }
}
