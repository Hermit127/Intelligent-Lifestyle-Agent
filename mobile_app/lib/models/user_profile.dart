/// 用户档案模型
class UserProfile {
  final int id;
  final String username;
  final String? email;
  final String? nickname;
  final String? avatarUrl;
  final int tokenBalance;
  final List<String>? allergies;
  final List<String>? dietaryPreferences;
  final int signinStreak;
  final DateTime? lastSigninDate;
  final DateTime createdAt;
  
  UserProfile({
    required this.id,
    required this.username,
    this.email,
    this.nickname,
    this.avatarUrl,
    required this.tokenBalance,
    this.allergies,
    this.dietaryPreferences,
    this.signinStreak = 0,
    this.lastSigninDate,
    required this.createdAt,
  });
  
  factory UserProfile.fromJson(Map<String, dynamic> json) {
    return UserProfile(
      id: json['id'],
      username: json['username'],
      email: json['email'],
      nickname: json['nickname'],
      avatarUrl: json['avatar_url'],
      tokenBalance: json['token_balance'],
      allergies: json['allergies'] != null 
        ? List<String>.from(json['allergies']) 
        : null,
      dietaryPreferences: json['dietary_preferences'] != null
        ? List<String>.from(json['dietary_preferences'])
        : null,
      signinStreak: json['signin_streak'] ?? 0,
      lastSigninDate: json['last_signin_date'] != null
        ? DateTime.parse(json['last_signin_date'])
        : null,
      createdAt: DateTime.parse(json['created_at']),
    );
  }
  
  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'username': username,
      'email': email,
      'nickname': nickname,
      'avatar_url': avatarUrl,
      'token_balance': tokenBalance,
      'allergies': allergies,
      'dietary_preferences': dietaryPreferences,
      'signin_streak': signinStreak,
      'last_signin_date': lastSigninDate?.toIso8601String(),
      'created_at': createdAt.toIso8601String(),
    };
  }
}

