import 'dart:math' as math;
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

class AppConfig {
  static const String appName = 'PeopleSync';
  static const double officeLatitude = 11.0168;
  static const double officeLongitude = 76.9558;
  static const double officeGeofenceRadiusMeters = 350.0;
  static const String defaultOfficeBssid = 'aa:bb:cc:dd:ee:01';

  static String get defaultBaseUrl {
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return 'http://127.0.0.1:8000';
  }

  static double haversineMeters(
    double lat1,
    double lon1,
    double lat2,
    double lon2,
  ) {
    const earthRadiusM = 6371000.0;
    final p1 = lat1 * math.pi / 180.0;
    final p2 = lat2 * math.pi / 180.0;
    final dp = (lat2 - lat1) * math.pi / 180.0;
    final dl = (lon2 - lon1) * math.pi / 180.0;
    final a =
        math.sin(dp / 2) * math.sin(dp / 2) +
        math.cos(p1) * math.cos(p2) * math.sin(dl / 2) * math.sin(dl / 2);
    return 2 * earthRadiusM * math.atan2(math.sqrt(a), math.sqrt(1 - a));
  }
}

class PeopleSyncTheme {
  static const Color paper = Color(0xFFF6F5F1);
  static const Color card = Color(0xFFFFFFFF);
  static const Color ink = Color(0xFF17181C);
  static const Color muted = Color(0xFF6B6F7B);
  static const Color border = Color(0xFFE4E2DC);
  static const Color indigo = Color(0xFF3F3BD6);
  static const Color teal = Color(0xFF17B6A0);
  static const Color amber = Color(0xFFE2A43B);
  static const Color danger = Color(0xFFD9434E);

  static ThemeData light() {
    final scheme = ColorScheme.fromSeed(
      seedColor: indigo,
      primary: indigo,
      secondary: teal,
      surface: card,
      error: danger,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: paper,
      cardTheme: const CardThemeData(
        color: card,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(14)),
          side: BorderSide(color: border),
        ),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: card,
        foregroundColor: ink,
        elevation: 0,
        surfaceTintColor: Colors.transparent,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: paper,
        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: border),
        ),
      ),
    );
  }
}
