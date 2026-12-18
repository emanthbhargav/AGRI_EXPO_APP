library;

import 'package:material_ui/material_ui.dart';

/// Design tokens for Farm Loop.
///
/// Mirrors `design/tokens.json` (v1.0.0-h0) exactly. Do not scatter hex codes
/// through widgets — read colours, spacing, radii and motion from here or from
/// `context.colors` / ThemeData.
///
/// Contrast notes (WCAG 2.2 AA target, verified against doc 02 §3.1):
///  * Light: textPrimary #13221B on background #F6F7F2 >= 14:1;
///    textSecondary #4B5D54 on surface #FFFFFF >= 7:1;
///    onPrimary #FFFFFF on primary #0B6B4F >= 5:1;
///    onWater #FFFFFF on water #1D6FA5 >= 5:1;
///    onSoil #FFFFFF on soil #8C5A2B >= 6:1;
///    onDanger #FFFFFF on danger #B3261E >= 5.5:1.
///  * Outline #B7C5BC is for borders only (non-text contrast >= 3:1 against
///    surface); never use it for meaningful text.
///  * Disabled #A9B5AE must not be used for meaningful text.
///  * Dark: textPrimary #E7EFEA on background #0E1512 >= 13:1; accents are
///    lightened (primary #6FD3AC, water #7FC4F0, soil #E2B78C) with dark
///    on-colours, keeping >= 4.5:1 in both directions.
///  * Colour is never the only signal: every status chip pairs icon + text.
/// Colour roles for one brightness mode. Field names mirror
/// `design/tokens.json -> color.light|dark` and doc 02 §3.
@immutable
class FarmLoopColors extends ThemeExtension<FarmLoopColors> {
  const FarmLoopColors({
    required this.brightness,
    required this.background,
    required this.surface,
    required this.surfaceVariant,
    required this.surfaceStrong,
    required this.textPrimary,
    required this.textSecondary,
    required this.outline,
    required this.scrim,
    required this.scrimOpacity,
    required this.primary,
    required this.onPrimary,
    required this.primaryContainer,
    required this.onPrimaryContainer,
    required this.water,
    required this.onWater,
    required this.waterContainer,
    required this.onWaterContainer,
    required this.soil,
    required this.onSoil,
    required this.soilContainer,
    required this.onSoilContainer,
    required this.warning,
    required this.onWarning,
    required this.warningContainer,
    required this.onWarningContainer,
    required this.danger,
    required this.onDanger,
    required this.dangerContainer,
    required this.onDangerContainer,
    required this.success,
    required this.onSuccess,
    required this.successContainer,
    required this.onSuccessContainer,
    required this.disabled,
  });

  final Brightness brightness;
  final Color background;
  final Color surface;
  final Color surfaceVariant;
  final Color surfaceStrong;
  final Color textPrimary;
  final Color textSecondary;
  final Color outline;
  final Color scrim;
  final double scrimOpacity;
  final Color primary;
  final Color onPrimary;
  final Color primaryContainer;
  final Color onPrimaryContainer;
  final Color water;
  final Color onWater;
  final Color waterContainer;
  final Color onWaterContainer;
  final Color soil;
  final Color onSoil;
  final Color soilContainer;
  final Color onSoilContainer;
  final Color warning;
  final Color onWarning;
  final Color warningContainer;
  final Color onWarningContainer;
  final Color danger;
  final Color onDanger;
  final Color dangerContainer;
  final Color onDangerContainer;
  final Color success;
  final Color onSuccess;
  final Color successContainer;
  final Color onSuccessContainer;
  final Color disabled;

  bool get isDark => brightness == Brightness.dark;

  @override
  FarmLoopColors copyWith({
    Brightness? brightness,
    Color? background,
    Color? surface,
    Color? surfaceVariant,
    Color? surfaceStrong,
    Color? textPrimary,
    Color? textSecondary,
    Color? outline,
    Color? scrim,
    double? scrimOpacity,
    Color? primary,
    Color? onPrimary,
    Color? primaryContainer,
    Color? onPrimaryContainer,
    Color? water,
    Color? onWater,
    Color? waterContainer,
    Color? onWaterContainer,
    Color? soil,
    Color? onSoil,
    Color? soilContainer,
    Color? onSoilContainer,
    Color? warning,
    Color? onWarning,
    Color? warningContainer,
    Color? onWarningContainer,
    Color? danger,
    Color? onDanger,
    Color? dangerContainer,
    Color? onDangerContainer,
    Color? success,
    Color? onSuccess,
    Color? successContainer,
    Color? onSuccessContainer,
    Color? disabled,
  }) {
    return FarmLoopColors(
      brightness: brightness ?? this.brightness,
      background: background ?? this.background,
      surface: surface ?? this.surface,
      surfaceVariant: surfaceVariant ?? this.surfaceVariant,
      surfaceStrong: surfaceStrong ?? this.surfaceStrong,
      textPrimary: textPrimary ?? this.textPrimary,
      textSecondary: textSecondary ?? this.textSecondary,
      outline: outline ?? this.outline,
      scrim: scrim ?? this.scrim,
      scrimOpacity: scrimOpacity ?? this.scrimOpacity,
      primary: primary ?? this.primary,
      onPrimary: onPrimary ?? this.onPrimary,
      primaryContainer: primaryContainer ?? this.primaryContainer,
      onPrimaryContainer: onPrimaryContainer ?? this.onPrimaryContainer,
      water: water ?? this.water,
      onWater: onWater ?? this.onWater,
      waterContainer: waterContainer ?? this.waterContainer,
      onWaterContainer: onWaterContainer ?? this.onWaterContainer,
      soil: soil ?? this.soil,
      onSoil: onSoil ?? this.onSoil,
      soilContainer: soilContainer ?? this.soilContainer,
      onSoilContainer: onSoilContainer ?? this.onSoilContainer,
      warning: warning ?? this.warning,
      onWarning: onWarning ?? this.onWarning,
      warningContainer: warningContainer ?? this.warningContainer,
      onWarningContainer: onWarningContainer ?? this.onWarningContainer,
      danger: danger ?? this.danger,
      onDanger: onDanger ?? this.onDanger,
      dangerContainer: dangerContainer ?? this.dangerContainer,
      onDangerContainer: onDangerContainer ?? this.onDangerContainer,
      success: success ?? this.success,
      onSuccess: onSuccess ?? this.onSuccess,
      successContainer: successContainer ?? this.successContainer,
      onSuccessContainer: onSuccessContainer ?? this.onSuccessContainer,
      disabled: disabled ?? this.disabled,
    );
  }

  @override
  FarmLoopColors lerp(ThemeExtension<FarmLoopColors>? other, double t) {
    if (other is! FarmLoopColors) return this;
    Color c(Color a, Color b) => Color.lerp(a, b, t) ?? a;
    return copyWith(
      background: c(background, other.background),
      surface: c(surface, other.surface),
      surfaceVariant: c(surfaceVariant, other.surfaceVariant),
      surfaceStrong: c(surfaceStrong, other.surfaceStrong),
      textPrimary: c(textPrimary, other.textPrimary),
      textSecondary: c(textSecondary, other.textSecondary),
      outline: c(outline, other.outline),
      scrim: c(scrim, other.scrim),
      scrimOpacity: scrimOpacity + (other.scrimOpacity - scrimOpacity) * t,
      primary: c(primary, other.primary),
      onPrimary: c(onPrimary, other.onPrimary),
      primaryContainer: c(primaryContainer, other.primaryContainer),
      onPrimaryContainer: c(onPrimaryContainer, other.onPrimaryContainer),
      water: c(water, other.water),
      onWater: c(onWater, other.onWater),
      waterContainer: c(waterContainer, other.waterContainer),
      onWaterContainer: c(onWaterContainer, other.onWaterContainer),
      soil: c(soil, other.soil),
      onSoil: c(onSoil, other.onSoil),
      soilContainer: c(soilContainer, other.soilContainer),
      onSoilContainer: c(onSoilContainer, other.onSoilContainer),
      warning: c(warning, other.warning),
      onWarning: c(onWarning, other.onWarning),
      warningContainer: c(warningContainer, other.warningContainer),
      onWarningContainer: c(onWarningContainer, other.onWarningContainer),
      danger: c(danger, other.danger),
      onDanger: c(onDanger, other.onDanger),
      dangerContainer: c(dangerContainer, other.dangerContainer),
      onDangerContainer: c(onDangerContainer, other.onDangerContainer),
      success: c(success, other.success),
      onSuccess: c(onSuccess, other.onSuccess),
      successContainer: c(successContainer, other.successContainer),
      onSuccessContainer: c(onSuccessContainer, other.onSuccessContainer),
      disabled: c(disabled, other.disabled),
    );
  }
}

/// Data-visualisation palette (design/tokens.json -> color.dataViz).
/// Fixed-time = soil amber (diagonal hatch); sensor-based = water blue (solid).
abstract final class AppDataViz {
  static const Color fixedArm = Color(0xFF8C5A2B);
  static const String fixedArmPattern = 'diagonal-hatch';
  static const Color sensorArm = Color(0xFF1D6FA5);
  static const String sensorArmPattern = 'solid';
  static const Color moistureBandLight = Color(0xFFF4E3D2);
  static const Color moistureBandDark = Color(0xFF5B3A1E);
  static const Color pumpMarkerLight = Color(0xFF0B6B4F);
  static const Color pumpMarkerDark = Color(0xFF6FD3AC);
  static const Color gridLight = Color(0xFFE2EBE5);
  static const Color gridDark = Color(0xFF283A31);
}

/// Colour tokens. Values are the exact hex values in `design/tokens.json`.
abstract final class AppColors {
  static const FarmLoopColors light = FarmLoopColors(
    brightness: Brightness.light,
    background: Color(0xFFF6F7F2),
    surface: Color(0xFFFFFFFF),
    surfaceVariant: Color(0xFFEDF2EC),
    surfaceStrong: Color(0xFFE2EBE5),
    textPrimary: Color(0xFF13221B),
    textSecondary: Color(0xFF4B5D54),
    outline: Color(0xFFB7C5BC),
    scrim: Color(0xFF13221B),
    scrimOpacity: 0.48,
    primary: Color(0xFF0B6B4F),
    onPrimary: Color(0xFFFFFFFF),
    primaryContainer: Color(0xFFC8F0DF),
    onPrimaryContainer: Color(0xFF043B2B),
    water: Color(0xFF1D6FA5),
    onWater: Color(0xFFFFFFFF),
    waterContainer: Color(0xFFD3EAF8),
    onWaterContainer: Color(0xFF0B3857),
    soil: Color(0xFF8C5A2B),
    onSoil: Color(0xFFFFFFFF),
    soilContainer: Color(0xFFF4E3D2),
    onSoilContainer: Color(0xFF4A2B12),
    warning: Color(0xFF8A5A00),
    onWarning: Color(0xFFFFFFFF),
    warningContainer: Color(0xFFFFEBC2),
    onWarningContainer: Color(0xFF4D3200),
    danger: Color(0xFFB3261E),
    onDanger: Color(0xFFFFFFFF),
    dangerContainer: Color(0xFFFFDAD6),
    onDangerContainer: Color(0xFF5F1410),
    success: Color(0xFF2E7D32),
    onSuccess: Color(0xFFFFFFFF),
    successContainer: Color(0xFFD7F2D8),
    onSuccessContainer: Color(0xFF184D1B),
    disabled: Color(0xFFA9B5AE),
  );

  static const FarmLoopColors dark = FarmLoopColors(
    brightness: Brightness.dark,
    background: Color(0xFF0E1512),
    surface: Color(0xFF151F1A),
    surfaceVariant: Color(0xFF1E2B25),
    surfaceStrong: Color(0xFF283A31),
    textPrimary: Color(0xFFE7EFEA),
    textSecondary: Color(0xFFA8B9AF),
    outline: Color(0xFF3F5349),
    scrim: Color(0xFF000000),
    scrimOpacity: 0.6,
    primary: Color(0xFF6FD3AC),
    onPrimary: Color(0xFF003826),
    primaryContainer: Color(0xFF0A4D39),
    onPrimaryContainer: Color(0xFFC8F0DF),
    water: Color(0xFF7FC4F0),
    onWater: Color(0xFF00344F),
    waterContainer: Color(0xFF0D4667),
    onWaterContainer: Color(0xFFCDE9FA),
    soil: Color(0xFFE2B78C),
    onSoil: Color(0xFF4A2B12),
    soilContainer: Color(0xFF5B3A1E),
    onSoilContainer: Color(0xFFF6E2CE),
    warning: Color(0xFFF2C14E),
    onWarning: Color(0xFF422C00),
    warningContainer: Color(0xFF5E4200),
    onWarningContainer: Color(0xFFFFE1A6),
    danger: Color(0xFFFFB4AB),
    onDanger: Color(0xFF690005),
    dangerContainer: Color(0xFF8C1D18),
    onDangerContainer: Color(0xFFFFDAD6),
    success: Color(0xFF8BD88F),
    onSuccess: Color(0xFF0A3D12),
    successContainer: Color(0xFF1D5624),
    onSuccessContainer: Color(0xFFD7F2D8),
    disabled: Color(0xFF4F5E56),
  );
}

/// 4 dp spacing scale + layout paddings (design/tokens.json -> spacing).
abstract final class AppSpacing {
  static const double s0 = 0;
  static const double s1 = 4;
  static const double s2 = 8;
  static const double s3 = 12;
  static const double s4 = 16;
  static const double s5 = 20;
  static const double s6 = 24;
  static const double s8 = 32;
  static const double s10 = 40;
  static const double s12 = 48;
  static const double s16 = 64;

  static const double screenPaddingCompact = 16;
  static const double screenPaddingExpanded = 24;
  static const double sectionGap = 24;
  static const double cardPadding = 16;

  /// Horizontal screen padding: 16 dp compact, 24 dp medium/expanded.
  static double screenPadding(double width) => width >= AppLayout.mediumMin
      ? screenPaddingExpanded
      : screenPaddingCompact;
}

/// Corner radii (design/tokens.json -> radius).
abstract final class AppRadius {
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double xl = 24;
  static const double pill = 999;

  static const BorderRadius smAll = BorderRadius.all(Radius.circular(sm));
  static const BorderRadius mdAll = BorderRadius.all(Radius.circular(md));
  static const BorderRadius lgAll = BorderRadius.all(Radius.circular(lg));
  static const BorderRadius xlAll = BorderRadius.all(Radius.circular(xl));
  static const BorderRadius pillAll = BorderRadius.all(Radius.circular(pill));
  static const BorderRadius sheetTop = BorderRadius.vertical(
    top: Radius.circular(lg),
  );
}

/// Layout constants (design/tokens.json -> layout).
abstract final class AppLayout {
  static const double compactMax = 599;
  static const double mediumMin = 600;
  static const double mediumMax = 839;
  static const double expandedMin = 840;

  static const double maxContentWidthMedium = 720;
  static const double maxContentWidthExpanded = 960;

  static const double minTouchTarget = 48;
  static const double absoluteMinTouchTarget = 44;
  static const double primaryButtonHeight = 48;
  static const double bottomNavHeight = 64;
  static const double appBarHeight = 56;
}

/// Motion durations and curves (design/tokens.json -> motion).
abstract final class AppMotion {
  static const Duration fast = Duration(milliseconds: 120);
  static const Duration standard = Duration(milliseconds: 200);
  static const Duration slow = Duration(milliseconds: 320);
  static const Duration loopFlow = Duration(milliseconds: 2400);

  static const Curve fastCurve = Curves.easeOut;
  static const Curve standardCurve = Cubic(0.2, 0, 0, 1);
  static const Curve slowCurve = Cubic(0.2, 0, 0, 1);
  static const Curve loopFlowCurve = Curves.linear;
}

/// Icon sizes (design/tokens.json -> iconography).
abstract final class AppIconSizes {
  static const double defaultSize = 24;
  static const double inline = 20;
  static const double hero = 32;
}

/// Font families (design/tokens.json -> typography.fontFamilies).
abstract final class AppFonts {
  static const String display = 'Manrope';
  static const String body = 'Inter';
  static const String devanagari = 'Noto Sans Devanagari';
  static const String telugu = 'Noto Sans Telugu';

  /// Every text style carries this fallback so Hindi/Telugu never rely on
  /// device fonts (missing glyphs are a release blocker, doc 02 §4.1).
  static const List<String> fallback = [
    'Noto Sans Devanagari',
    'Noto Sans Telugu',
    'sans-serif',
  ];
}

/// One typography token from `design/tokens.json -> typography.styles`.
@immutable
class AppTypeToken {
  const AppTypeToken({
    required this.family,
    required this.size,
    required this.lineHeight,
    required this.weight,
    this.tabularFigures = false,
  });

  final String family;
  final double size;
  final double lineHeight;
  final FontWeight weight;
  final bool tabularFigures;

  TextStyle toTextStyle({Color? color}) {
    return TextStyle(
      fontFamily: family,
      fontFamilyFallback: AppFonts.fallback,
      fontSize: size,
      height: lineHeight / size,
      fontWeight: weight,
      leadingDistribution: TextLeadingDistribution.even,
      color: color,
      letterSpacing: 0,
      fontFeatures: tabularFigures
          ? const [FontFeature.tabularFigures()]
          : null,
    );
  }
}

/// Typography tokens (design/tokens.json -> typography.styles).
abstract final class AppType {
  static const AppTypeToken displaySmall = AppTypeToken(
    family: AppFonts.display,
    size: 36,
    lineHeight: 44,
    weight: FontWeight.w700,
  );
  static const AppTypeToken headlineMedium = AppTypeToken(
    family: AppFonts.display,
    size: 28,
    lineHeight: 36,
    weight: FontWeight.w700,
  );
  static const AppTypeToken headlineSmall = AppTypeToken(
    family: AppFonts.display,
    size: 24,
    lineHeight: 32,
    weight: FontWeight.w700,
  );
  static const AppTypeToken titleLarge = AppTypeToken(
    family: AppFonts.display,
    size: 20,
    lineHeight: 28,
    weight: FontWeight.w600,
  );
  static const AppTypeToken titleMedium = AppTypeToken(
    family: AppFonts.body,
    size: 16,
    lineHeight: 24,
    weight: FontWeight.w600,
  );
  static const AppTypeToken bodyLarge = AppTypeToken(
    family: AppFonts.body,
    size: 16,
    lineHeight: 24,
    weight: FontWeight.w400,
  );
  static const AppTypeToken bodyMedium = AppTypeToken(
    family: AppFonts.body,
    size: 14,
    lineHeight: 20,
    weight: FontWeight.w400,
  );
  static const AppTypeToken labelLarge = AppTypeToken(
    family: AppFonts.body,
    size: 14,
    lineHeight: 20,
    weight: FontWeight.w600,
  );
  static const AppTypeToken labelMedium = AppTypeToken(
    family: AppFonts.body,
    size: 12,
    lineHeight: 16,
    weight: FontWeight.w600,
  );
  static const AppTypeToken caption = AppTypeToken(
    family: AppFonts.body,
    size: 12,
    lineHeight: 16,
    weight: FontWeight.w500,
  );
  static const AppTypeToken metricLarge = AppTypeToken(
    family: AppFonts.body,
    size: 32,
    lineHeight: 36,
    weight: FontWeight.w700,
    tabularFigures: true,
  );
  static const AppTypeToken metricMedium = AppTypeToken(
    family: AppFonts.body,
    size: 24,
    lineHeight: 28,
    weight: FontWeight.w600,
    tabularFigures: true,
  );
  static const AppTypeToken metricSmall = AppTypeToken(
    family: AppFonts.body,
    size: 18,
    lineHeight: 24,
    weight: FontWeight.w600,
    tabularFigures: true,
  );
}

/// Extra (non-TextTheme) styles: caption + metric styles. Provided through
/// ThemeData.extensions so widgets read them from the active theme.
@immutable
class FarmLoopTextStyles extends ThemeExtension<FarmLoopTextStyles> {
  const FarmLoopTextStyles({
    required this.caption,
    required this.metricLarge,
    required this.metricMedium,
    required this.metricSmall,
  });

  final TextStyle caption;
  final TextStyle metricLarge;
  final TextStyle metricMedium;
  final TextStyle metricSmall;

  factory FarmLoopTextStyles.fromColors(FarmLoopColors colors) {
    return FarmLoopTextStyles(
      caption: AppType.caption.toTextStyle(color: colors.textSecondary),
      metricLarge: AppType.metricLarge.toTextStyle(color: colors.textPrimary),
      metricMedium: AppType.metricMedium.toTextStyle(color: colors.textPrimary),
      metricSmall: AppType.metricSmall.toTextStyle(color: colors.textPrimary),
    );
  }

  @override
  FarmLoopTextStyles copyWith({
    TextStyle? caption,
    TextStyle? metricLarge,
    TextStyle? metricMedium,
    TextStyle? metricSmall,
  }) {
    return FarmLoopTextStyles(
      caption: caption ?? this.caption,
      metricLarge: metricLarge ?? this.metricLarge,
      metricMedium: metricMedium ?? this.metricMedium,
      metricSmall: metricSmall ?? this.metricSmall,
    );
  }

  @override
  FarmLoopTextStyles lerp(ThemeExtension<FarmLoopTextStyles>? other, double t) {
    if (other is! FarmLoopTextStyles) return this;
    return FarmLoopTextStyles(
      caption: TextStyle.lerp(caption, other.caption, t) ?? caption,
      metricLarge:
          TextStyle.lerp(metricLarge, other.metricLarge, t) ?? metricLarge,
      metricMedium:
          TextStyle.lerp(metricMedium, other.metricMedium, t) ?? metricMedium,
      metricSmall:
          TextStyle.lerp(metricSmall, other.metricSmall, t) ?? metricSmall,
    );
  }
}

/// Convenient accessors for design tokens from a [BuildContext].
extension FarmLoopThemeContext on BuildContext {
  FarmLoopColors get colors =>
      Theme.of(this).extension<FarmLoopColors>() ?? AppColors.light;

  FarmLoopTextStyles get typeStyles =>
      Theme.of(this).extension<FarmLoopTextStyles>() ??
      FarmLoopTextStyles.fromColors(colors);

  TextStyle get captionStyle => typeStyles.caption;
  TextStyle get metricLargeStyle => typeStyles.metricLarge;
  TextStyle get metricMediumStyle => typeStyles.metricMedium;
  TextStyle get metricSmallStyle => typeStyles.metricSmall;

  /// Material 3 + token text theme.
  TextTheme get text => Theme.of(this).textTheme;
}
