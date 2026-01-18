/// Token 记录模型
class TokenRecord {
  final int id;
  final int amount;
  final int balanceAfter;
  final String transactionType;
  final String? description;
  final DateTime createdAt;
  
  TokenRecord({
    required this.id,
    required this.amount,
    required this.balanceAfter,
    required this.transactionType,
    this.description,
    required this.createdAt,
  });
  
  factory TokenRecord.fromJson(Map<String, dynamic> json) {
    return TokenRecord(
      id: json['id'],
      amount: json['amount'],
      balanceAfter: json['balance_after'],
      transactionType: json['transaction_type'],
      description: json['description'],
      createdAt: DateTime.parse(json['created_at']),
    );
  }
  
  String get typeDisplay {
    switch (transactionType) {
      case 'signin':
        return '每日签到';
      case 'menu_recognition':
        return '菜单识别';
      case 'travel_planning':
        return '旅游规划';
      case 'gift':
        return '系统赠送';
      default:
        return '其他';
    }
  }
  
  bool get isIncome => amount > 0;
}

