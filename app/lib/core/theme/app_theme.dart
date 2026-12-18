import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import 'tokens.dart';

/// Builds the light and dark [ThemeData] for Farm Loop from design tokens.
///
/// The [ColorScheme] is built from explicit token roles (never
/// `ColorScheme.fromSeed`) so contrast stays predictable, as required by
/// doc 02 §3. Widgets should read extended roles (water, soil, warning,
/// success, containers) from [FarmLoopColors] via `context.colors`.
abstract final class AppTheme {
  static ThemeData light() => _build(AppColors.light);

  static ThemeData dark() => _build(AppColors.dark);

  static ThemeData _build(FarmLoopColors c) {
    final isDark = c.isDark;
    final brightness = c.brightness;

    final colorScheme = ColorScheme(
      brightness: brightness,
      primary: c.primary,
      onPrimary: c.onPrimary,
      primaryContainer: c.primaryContainer,
      onPrimaryContainer: c.onPrimaryContainer,
      secondary: c.water,
      onSecondary: c.onWater,
      secondaryContainer: c.waterContainer,
      onSecondaryContainer: c.onWaterContainer,
      tertiary: c.soil,
      onTertiary: c.onSoil,
      tertiaryContainer: c.soilContainer,
      onTertiaryContainer: c.onSoilContainer,
      error: c.danger,
      onError: c.onDanger,
      errorContainer: c.dangerContainer,
      onErrorContainer: c.onDangerContainer,
      surface: c.surface,
      onSurface: c.textPrimary,
      onSurfaceVariant: c.textSecondary,
      surfaceContainerLowest: c.background,
      surfaceContainerLow: c.surface,
      surfaceContainer: c.surfaceVariant,
      surfaceContainerHigh: c.surfaceStrong,
      surfaceContainerHighest: c.surfaceStrong,
      surfaceDim: c.background,
      surfaceBright: c.surface,
      outline: c.outline,
      outlineVariant: c.outline.withValues(alpha: 0.55),
      shadow: Colors.black,
      scrim: c.scrim.withValues(alpha: c.scrimOpacity),
      inverseSurface: c.textPrimary,
      onInverseSurface: c.surface,
      inversePrimary: c.primaryContainer,
    );

    final textTheme =
        TextTheme(
          displaySmall: AppType.displaySmall.toTextStyle(color: c.textPrimary),
          headlineMedium: AppType.headlineMedium.toTextStyle(
            color: c.textPrimary,
          ),
          headlineSmall: AppType.headlineSmall.toTextStyle(
            color: c.textPrimary,
          ),
          titleLarge: AppType.titleLarge.toTextStyle(color: c.textPrimary),
          titleMedium: AppType.titleMedium.toTextStyle(color: c.textPrimary),
          bodyLarge: AppType.bodyLarge.toTextStyle(color: c.textPrimary),
          bodyMedium: AppType.bodyMedium.toTextStyle(color: c.textPrimary),
          bodySmall: AppType.caption.toTextStyle(color: c.textSecondary),
          labelLarge: AppType.labelLarge.toTextStyle(color: c.textPrimary),
          labelMedium: AppType.labelMedium.toTextStyle(color: c.textSecondary),
          labelSmall: AppType.caption.toTextStyle(color: c.textSecondary),
        ).apply(
          fontFamily: AppFonts.body,
          fontFamilyFallback: AppFonts.fallback,
          displayColor: c.textPrimary,
          bodyColor: c.textPrimary,
        );

    final textStyles = FarmLoopTextStyles.fromColors(c);
    final cardOutline = BorderSide(color: c.outline.withValues(alpha: 0.7));

    OutlineInputBorder outlineBorder(Color color, [double width = 1]) =>
        OutlineInputBorder(
          borderRadius: AppRadius.smAll,
          borderSide: BorderSide(color: color, width: width),
        );

    final iconButtonStyle = ButtonStyle(
      minimumSize: const WidgetStatePropertyAll(
        Size(AppLayout.minTouchTarget, AppLayout.minTouchTarget),
      ),
      padding: const WidgetStatePropertyAll(EdgeInsets.all(12)),
      tapTargetSize: MaterialTapTargetSize.padded,
      foregroundColor: WidgetStateProperty.resolveWith(
        (states) =>
            states.contains(WidgetState.disabled) ? c.disabled : c.textPrimary,
      ),
      overlayColor: WidgetStatePropertyAll(c.primary.withValues(alpha: 0.08)),
    );

    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: c.background,
      canvasColor: c.background,
      dividerColor: c.outline.withValues(alpha: 0.55),
      fontFamily: AppFonts.body,
      fontFamilyFallback: AppFonts.fallback,
      textTheme: textTheme,
      primaryTextTheme: textTheme,
      extensions: <ThemeExtension<dynamic>>[c, textStyles],
      materialTapTargetSize: MaterialTapTargetSize.padded,
      visualDensity: VisualDensity.standard,
      splashFactory: InkRipple.splashFactory,

      appBarTheme: AppBarTheme(
        backgroundColor: c.background,
        foregroundColor: c.textPrimary,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        toolbarHeight: AppLayout.appBarHeight,
        titleSpacing: AppSpacing.s4,
        titleTextStyle: AppType.titleLarge.toTextStyle(color: c.textPrimary),
        iconTheme: IconThemeData(color: c.textPrimary, size: 24),
        actionsIconTheme: IconThemeData(color: c.textPrimary, size: 24),
        systemOverlayStyle: isDark
            ? SystemUiOverlayStyle.light
            : SystemUiOverlayStyle.dark,
      ),

      filledButtonTheme: FilledButtonThemeData(
        style:
            FilledButton.styleFrom(
              backgroundColor: c.primary,
              foregroundColor: c.onPrimary,
              disabledBackgroundColor: c.surfaceStrong,
              disabledForegroundColor: c.textSecondary,
              minimumSize: const Size(64, AppLayout.primaryButtonHeight),
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
              shape: RoundedRectangleBorder(borderRadius: AppRadius.mdAll),
              textStyle: AppType.labelLarge.toTextStyle(),
              elevation: 0,
              tapTargetSize: MaterialTapTargetSize.padded,
            ).copyWith(
              overlayColor: WidgetStatePropertyAll(
                c.onPrimary.withValues(alpha: 0.12),
              ),
            ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: c.primary,
          backgroundColor: c.surface,
          disabledForegroundColor: c.textSecondary,
          minimumSize: const Size(64, AppLayout.primaryButtonHeight),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          side: BorderSide(color: c.primary.withValues(alpha: 0.65)),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.mdAll),
          textStyle: AppType.labelLarge.toTextStyle(),
          tapTargetSize: MaterialTapTargetSize.padded,
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: c.primary,
          disabledForegroundColor: c.textSecondary,
          minimumSize: const Size(
            AppLayout.minTouchTarget,
            AppLayout.minTouchTarget,
          ),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.smAll),
          textStyle: AppType.labelLarge.toTextStyle(),
          tapTargetSize: MaterialTapTargetSize.padded,
        ),
      ),
      iconButtonTheme: IconButtonThemeData(style: iconButtonStyle),
      floatingActionButtonTheme: FloatingActionButtonThemeData(
        backgroundColor: c.primaryContainer,
        foregroundColor: c.onPrimaryContainer,
        elevation: 2,
      ),

      cardTheme: CardThemeData(
        color: c.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: AppRadius.lgAll,
          side: cardOutline,
        ),
        clipBehavior: Clip.antiAlias,
      ),
      listTileTheme: ListTileThemeData(
        iconColor: c.textSecondary,
        textColor: c.textPrimary,
        titleTextStyle: AppType.titleMedium.toTextStyle(color: c.textPrimary),
        subtitleTextStyle: AppType.bodyMedium.toTextStyle(
          color: c.textSecondary,
        ),
        leadingAndTrailingTextStyle: AppType.bodyMedium.toTextStyle(
          color: c.textSecondary,
        ),
        minVerticalPadding: 10,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        shape: RoundedRectangleBorder(borderRadius: AppRadius.mdAll),
      ),
      dividerTheme: DividerThemeData(
        color: c.outline.withValues(alpha: 0.55),
        thickness: 1,
        space: 1,
      ),
      navigationBarTheme: NavigationBarThemeData(
        height: AppLayout.bottomNavHeight,
        backgroundColor: c.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        indicatorColor: c.primaryContainer,
        indicatorShape: const StadiumBorder(),
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return AppType.labelMedium.toTextStyle(
            color: selected ? c.primary : c.textSecondary,
          );
        }),
        iconTheme: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return IconThemeData(
            color: selected ? c.onPrimaryContainer : c.textSecondary,
            size: 24,
          );
        }),
      ),
      bottomNavigationBarTheme: BottomNavigationBarThemeData(
        backgroundColor: c.surface,
        selectedItemColor: c.primary,
        unselectedItemColor: c.textSecondary,
        type: BottomNavigationBarType.fixed,
      ),

      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: c.surface,
        isDense: false,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 14,
          vertical: 14,
        ),
        labelStyle: AppType.bodyLarge.toTextStyle(color: c.textSecondary),
        floatingLabelStyle: AppType.bodyMedium.toTextStyle(color: c.primary),
        hintStyle: AppType.bodyLarge.toTextStyle(color: c.textSecondary),
        helperStyle: AppType.caption.toTextStyle(color: c.textSecondary),
        helperMaxLines: 4,
        errorStyle: AppType.caption.toTextStyle(color: c.danger),
        errorMaxLines: 4,
        border: outlineBorder(c.outline),
        enabledBorder: outlineBorder(c.outline),
        focusedBorder: outlineBorder(c.primary, 2),
        errorBorder: outlineBorder(c.danger),
        focusedErrorBorder: outlineBorder(c.danger, 2),
        disabledBorder: outlineBorder(c.outline.withValues(alpha: 0.5)),
        prefixIconColor: c.textSecondary,
        suffixIconColor: c.textSecondary,
      ),

      chipTheme: ChipThemeData(
        backgroundColor: c.surfaceStrong,
        selectedColor: c.primaryContainer,
        disabledColor: c.surfaceVariant,
        side: BorderSide(color: c.outline.withValues(alpha: 0.7)),
        shape: RoundedRectangleBorder(borderRadius: AppRadius.smAll),
        labelStyle: AppType.labelLarge.toTextStyle(color: c.textPrimary),
        secondaryLabelStyle: AppType.labelLarge.toTextStyle(
          color: c.onPrimaryContainer,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        showCheckmark: true,
      ),

      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: c.surface,
        modalBackgroundColor: c.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 2,
        modalElevation: 2,
        shape: const RoundedRectangleBorder(borderRadius: AppRadius.sheetTop),
        showDragHandle: true,
        dragHandleColor: c.outline,
        dragHandleSize: const Size(36, 4),
        clipBehavior: Clip.antiAlias,
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: c.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 2,
        shape: RoundedRectangleBorder(borderRadius: AppRadius.lgAll),
        titleTextStyle: AppType.titleLarge.toTextStyle(color: c.textPrimary),
        contentTextStyle: AppType.bodyMedium.toTextStyle(
          color: c.textSecondary,
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: c.textPrimary,
        elevation: 2,
        insetPadding: const EdgeInsets.all(AppSpacing.s4),
        shape: RoundedRectangleBorder(borderRadius: AppRadius.mdAll),
        contentTextStyle: AppType.bodyMedium.toTextStyle(color: c.surface),
        actionTextColor: isDark ? c.background : c.primaryContainer,
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        color: c.primary,
        linearTrackColor: c.surfaceStrong,
        circularTrackColor: Colors.transparent,
      ),
      radioTheme: RadioThemeData(
        fillColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.disabled)) return c.disabled;
          if (states.contains(WidgetState.selected)) return c.primary;
          return c.textSecondary;
        }),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith(
          (states) =>
              states.contains(WidgetState.selected) ? c.onPrimary : c.surface,
        ),
        trackColor: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? c.primary
              : c.surfaceStrong,
        ),
        trackOutlineColor: WidgetStatePropertyAll(c.outline),
      ),
      tooltipTheme: TooltipThemeData(
        decoration: BoxDecoration(
          color: c.textPrimary,
          borderRadius: AppRadius.smAll,
        ),
        textStyle: AppType.bodyMedium.toTextStyle(color: c.surface),
        waitDuration: const Duration(milliseconds: 500),
      ),
      scrollbarTheme: ScrollbarThemeData(
        thumbColor: WidgetStatePropertyAll(c.outline.withValues(alpha: 0.8)),
      ),
    );
  }
}
