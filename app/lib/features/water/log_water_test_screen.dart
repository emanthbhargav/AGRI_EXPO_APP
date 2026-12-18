import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/water_test.dart';
import '../../core/network/localized_error.dart';
import '../../core/providers/providers.dart';
import '../../core/theme/tokens.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/widgets.dart';
import '../../l10n/generated/app_localizations.dart';

/// S-07 Log water test: pH, ammonia, nitrite, optional temperature + notes
/// (doc 02 §10.8).
class LogWaterTestScreen extends ConsumerStatefulWidget {
  const LogWaterTestScreen({super.key});

  @override
  ConsumerState<LogWaterTestScreen> createState() => _LogWaterTestScreenState();
}

class _LogWaterTestScreenState extends ConsumerState<LogWaterTestScreen> {
  static const int _notesMaxChars = 500;

  final _formKey = GlobalKey<FormState>();
  final _phController = TextEditingController();
  final _ammoniaController = TextEditingController();
  final _nitriteController = TextEditingController();
  final _tempController = TextEditingController();
  final _notesController = TextEditingController();

  late DateTime _testedAt;
  bool _dateTimeError = false;
  bool _saving = false;
  String? _saveError;

  @override
  void initState() {
    super.initState();
    _testedAt = ref.read(nowProvider)();
  }

  @override
  void dispose() {
    _phController.dispose();
    _ammoniaController.dispose();
    _nitriteController.dispose();
    _tempController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  double? _parseDecimal(String raw) {
    final text = raw.trim().replaceAll(',', '.');
    if (text.isEmpty) return null;
    final value = double.tryParse(text);
    if (value == null || !value.isFinite) return null;
    return value;
  }

  String? _validateRequiredNumber(
    String? raw, {
    required AppLocalizations l10n,
    required double min,
    required double max,
  }) {
    final text = (raw ?? '').trim();
    if (text.isEmpty) return l10n.logTestRequired;
    final value = _parseDecimal(text);
    if (value == null) return l10n.logTestInvalidNumber;
    if (value < min || value > max) {
      return l10n.logTestRangeError(
        min: formatNumber(min),
        max: formatNumber(max),
      );
    }
    return null;
  }

  String? _validateTemp(String? raw, AppLocalizations l10n) {
    final text = (raw ?? '').trim();
    if (text.isEmpty) return null;
    final value = _parseDecimal(text);
    if (value == null) return l10n.logTestInvalidNumber;
    if (value < 0 || value > 45) {
      return l10n.logTestRangeError(
        min: formatNumber(0),
        max: formatNumber(45),
      );
    }
    return null;
  }

  String? _validateNotes(String? raw, AppLocalizations l10n) {
    final trimmed = (raw ?? '').trim();
    if (trimmed.runes.length > _notesMaxChars) {
      return l10n.logTestNotesTooLong;
    }
    return null;
  }

  /// Non-blocking preview when a valid value falls outside the site range.
  String? _thresholdWarning(
    String raw, {
    required AppLocalizations l10n,
    required double hardMin,
    required double hardMax,
    double? rangeMin,
    required double rangeMax,
  }) {
    final value = _parseDecimal(raw);
    if (value == null || value < hardMin || value > hardMax) return null;
    if (rangeMin != null && value < rangeMin) {
      return l10n.logTestOutOfRangeBelow;
    }
    if (value > rangeMax) return l10n.logTestOutOfRangeAbove;
    return null;
  }

  bool _isTestedAtInWindow(DateTime now) {
    final earliest = now.subtract(const Duration(days: 7));
    return !_testedAt.isAfter(now) && !_testedAt.isBefore(earliest);
  }

  Future<void> _pickDateTime() async {
    if (_saving) return;
    final now = ref.read(nowProvider)();
    final earliest = now.subtract(const Duration(days: 7));
    var initial = _testedAt;
    if (initial.isAfter(now)) initial = now;
    if (initial.isBefore(earliest)) initial = earliest;

    final pickedDate = await showDatePicker(
      context: context,
      initialDate: DateUtils.dateOnly(initial),
      firstDate: DateUtils.dateOnly(earliest),
      lastDate: DateUtils.dateOnly(now),
    );
    if (pickedDate == null || !mounted) return;

    final pickedTime = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(initial),
    );
    if (pickedTime == null || !mounted) return;

    var candidate = DateTime(
      pickedDate.year,
      pickedDate.month,
      pickedDate.day,
      pickedTime.hour,
      pickedTime.minute,
    );
    var clamped = false;
    if (candidate.isAfter(now)) {
      candidate = now;
      clamped = true;
    } else if (candidate.isBefore(earliest)) {
      candidate = earliest;
      clamped = true;
    }
    setState(() {
      _testedAt = candidate;
      _dateTimeError = clamped;
    });
  }

  Future<void> _save() async {
    if (_saving) return;
    final l10n = AppLocalizations.of(context);
    final now = ref.read(nowProvider)();
    if (!_isTestedAtInWindow(now)) {
      setState(() => _dateTimeError = true);
      return;
    }
    if (_dateTimeError) {
      setState(() => _dateTimeError = false);
    }
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final ph = _parseDecimal(_phController.text);
    final ammonia = _parseDecimal(_ammoniaController.text);
    final nitrite = _parseDecimal(_nitriteController.text);
    if (ph == null || ammonia == null || nitrite == null) return;
    final temp = _parseDecimal(_tempController.text);
    final notes = _notesController.text.trim();

    FocusScope.of(context).unfocus();
    setState(() {
      _saving = true;
      _saveError = null;
    });

    try {
      await ref
          .read(liveDataProvider.notifier)
          .logWaterTest(
            WaterTestInput(
              testedAt: _testedAt.toUtc(),
              ph: ph,
              ammoniaPpm: ammonia,
              nitritePpm: nitrite,
              tempC: temp,
              notes: notes.isEmpty ? null : notes,
            ),
          );
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } catch (error) {
      if (!mounted) return;
      final localized = localizeError(l10n, error);
      setState(() {
        _saving = false;
        _saveError = localized.body;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final c = context.colors;
    final offline = ref.watch(isOfflineProvider);
    final width = MediaQuery.sizeOf(context).width;
    final pad = AppSpacing.screenPadding(width);

    final phWarning = _thresholdWarning(
      _phController.text,
      l10n: l10n,
      hardMin: 0,
      hardMax: 14,
      rangeMin: WaterQualityDefaults.phMin,
      rangeMax: WaterQualityDefaults.phMax,
    );
    final ammoniaWarning = _thresholdWarning(
      _ammoniaController.text,
      l10n: l10n,
      hardMin: 0,
      hardMax: 8,
      rangeMax: WaterQualityDefaults.ammoniaMaxPpm,
    );
    final nitriteWarning = _thresholdWarning(
      _nitriteController.text,
      l10n: l10n,
      hardMin: 0,
      hardMax: 5,
      rangeMax: WaterQualityDefaults.nitriteMaxPpm,
    );

    return Scaffold(
      backgroundColor: c.background,
      appBar: AppBar(title: Text(l10n.logTestTitle)),
      resizeToAvoidBottomInset: true,
      body: SafeArea(
        top: false,
        child: SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(pad, AppSpacing.s4, pad, AppSpacing.s8),
          keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
          child: Align(
            alignment: Alignment.topCenter,
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 560),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Semantics(
                      button: true,
                      child: InkWell(
                        key: const Key('logTestDateTime'),
                        onTap: _saving ? null : _pickDateTime,
                        borderRadius: AppRadius.smAll,
                        child: InputDecorator(
                          decoration: InputDecoration(
                            labelText: l10n.logTestDateTime,
                            helperText: l10n.logTestDateTimeHelper,
                            errorText: _dateTimeError
                                ? l10n.logTestDateTimeError
                                : null,
                            prefixIcon: const Icon(
                              Icons.event_outlined,
                              size: 20,
                            ),
                            suffixIcon: const Icon(Icons.arrow_drop_down),
                          ),
                          child: Text(
                            formatAbsoluteDateTime(_testedAt),
                            style: AppType.bodyLarge.toTextStyle(
                              color: _saving ? c.textSecondary : c.textPrimary,
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    TextFormField(
                      key: const Key('logTestPh'),
                      controller: _phController,
                      enabled: !_saving,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      textInputAction: TextInputAction.next,
                      autovalidateMode: AutovalidateMode.onUserInteraction,
                      decoration: InputDecoration(
                        labelText: l10n.logTestPhLabel,
                        helperText: l10n.waterRangePh(
                          min: formatNumber(
                            WaterQualityDefaults.phMin,
                            maxDecimals: 1,
                          ),
                          max: formatNumber(
                            WaterQualityDefaults.phMax,
                            maxDecimals: 1,
                          ),
                        ),
                      ),
                      validator: (value) => _validateRequiredNumber(
                        value,
                        l10n: l10n,
                        min: 0,
                        max: 14,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                    if (phWarning != null) _WarningPreview(message: phWarning),
                    const SizedBox(height: AppSpacing.s4),
                    TextFormField(
                      key: const Key('logTestAmmonia'),
                      controller: _ammoniaController,
                      enabled: !_saving,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      textInputAction: TextInputAction.next,
                      autovalidateMode: AutovalidateMode.onUserInteraction,
                      decoration: InputDecoration(
                        labelText: l10n.logTestAmmoniaLabel,
                        helperText: l10n.waterRangeMax(
                          max: formatNumber(WaterQualityDefaults.ammoniaMaxPpm),
                        ),
                      ),
                      validator: (value) => _validateRequiredNumber(
                        value,
                        l10n: l10n,
                        min: 0,
                        max: 8,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                    if (ammoniaWarning != null)
                      _WarningPreview(message: ammoniaWarning),
                    const SizedBox(height: AppSpacing.s4),
                    TextFormField(
                      key: const Key('logTestNitrite'),
                      controller: _nitriteController,
                      enabled: !_saving,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      textInputAction: TextInputAction.next,
                      autovalidateMode: AutovalidateMode.onUserInteraction,
                      decoration: InputDecoration(
                        labelText: l10n.logTestNitriteLabel,
                        helperText: l10n.waterRangeMax(
                          max: formatNumber(WaterQualityDefaults.nitriteMaxPpm),
                        ),
                      ),
                      validator: (value) => _validateRequiredNumber(
                        value,
                        l10n: l10n,
                        min: 0,
                        max: 5,
                      ),
                      onChanged: (_) => setState(() {}),
                    ),
                    if (nitriteWarning != null)
                      _WarningPreview(message: nitriteWarning),
                    const SizedBox(height: AppSpacing.s4),
                    TextFormField(
                      key: const Key('logTestTemp'),
                      controller: _tempController,
                      enabled: !_saving,
                      keyboardType: const TextInputType.numberWithOptions(
                        decimal: true,
                      ),
                      textInputAction: TextInputAction.next,
                      autovalidateMode: AutovalidateMode.onUserInteraction,
                      decoration: InputDecoration(
                        labelText: l10n.logTestTempLabel,
                        helperText: l10n.logTestTempHelper,
                      ),
                      validator: (value) => _validateTemp(value, l10n),
                      onChanged: (_) => setState(() {}),
                    ),
                    const SizedBox(height: AppSpacing.s4),
                    TextFormField(
                      key: const Key('logTestNotes'),
                      controller: _notesController,
                      enabled: !_saving,
                      keyboardType: TextInputType.multiline,
                      textInputAction: TextInputAction.newline,
                      minLines: 3,
                      maxLines: 3,
                      maxLength: _notesMaxChars,
                      maxLengthEnforcement: MaxLengthEnforcement.none,
                      autovalidateMode: AutovalidateMode.onUserInteraction,
                      decoration: InputDecoration(
                        labelText: l10n.logTestNotesLabel,
                        helperText: l10n.logTestNotesHelper,
                        alignLabelWithHint: true,
                      ),
                      validator: (value) => _validateNotes(value, l10n),
                      onChanged: (_) => setState(() {}),
                    ),
                    if (_saveError != null) ...[
                      const SizedBox(height: AppSpacing.s4),
                      _InlineErrorBox(message: _saveError!),
                    ],
                    const SizedBox(height: AppSpacing.s5),
                    PrimaryButton(
                      key: const Key('logTestSaveButton'),
                      label: _saving
                          ? l10n.logTestSaving
                          : l10n.logTestSaveButton,
                      loading: _saving,
                      onPressed: (_saving || offline) ? null : _save,
                    ),
                    if (offline) ...[
                      const SizedBox(height: AppSpacing.s2),
                      Text(
                        l10n.waterSaveOffline,
                        style: AppType.caption.toTextStyle(
                          color: c.textSecondary,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _WarningPreview extends StatelessWidget {
  const _WarningPreview({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.s2),
      child: Container(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.s2,
          vertical: AppSpacing.s1,
        ),
        decoration: BoxDecoration(
          color: c.warningContainer,
          borderRadius: AppRadius.smAll,
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 1),
              child: Icon(
                Icons.warning_amber_rounded,
                size: 16,
                color: c.onWarningContainer,
              ),
            ),
            const SizedBox(width: AppSpacing.s1),
            Expanded(
              child: Text(
                message,
                style: AppType.caption.toTextStyle(color: c.onWarningContainer),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _InlineErrorBox extends StatelessWidget {
  const _InlineErrorBox({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.all(AppSpacing.s3),
        decoration: BoxDecoration(
          color: c.dangerContainer,
          borderRadius: AppRadius.mdAll,
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.error_outline,
              size: AppIconSizes.inline,
              color: c.onDangerContainer,
            ),
            const SizedBox(width: AppSpacing.s2),
            Expanded(
              child: Text(
                message,
                style: AppType.bodyMedium.toTextStyle(
                  color: c.onDangerContainer,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
