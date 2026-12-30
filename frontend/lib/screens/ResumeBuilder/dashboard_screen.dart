import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:go_router/go_router.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../models/ResumeBuilder/tool_item.dart';
import '../../utils/ResumeBuilder/constants.dart';
import '../../widgets/ResumeBuilder/animated_gradient_background.dart';
import '../../widgets/ResumeBuilder/floating_wrapper.dart';
import '../../cards/ResumeBuilder/glass_card.dart';

/// Main DocuForge dashboard screen:
/// - Standalone dark glassmorphic hero header with status chips & primary CTA
/// - Balanced responsive tool layout (3+2 desktop, 2+2+1 tablet, 1-col mobile)
/// - Top-aligned titles inside uniform Floating GlassCard tiles
/// - Staggered entry animations
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  static const List<ToolItem> _tools = [
    ToolItem(
      name: 'AI Resume Builder',
      description: 'Craft compelling resumes with AI assistance and live preview',
      icon: Icons.rocket_launch_rounded,
      route: '/resume-builder/ai-resume',
      gradientColors: [Color(0xFF00D4FF), Color(0xFF7B2FBE)],
    ),
    ToolItem(
      name: 'Merge & Split PDF',
      description: 'Combine multiple PDFs or extract specific pages effortlessly',
      icon: Icons.call_merge_rounded,
      route: '/resume-builder/merge-split',
      gradientColors: [Color(0xFFFF9100), Color(0xFFFF6D00)],
    ),
    ToolItem(
      name: 'Format Converter',
      description: 'Convert, compress, and enhance files with OCR fallback',
      icon: Icons.swap_horiz_rounded,
      route: '/resume-builder/format-converter',
      gradientColors: [Color(0xFF00E676), Color(0xFF00BFA5)],
    ),
    ToolItem(
      name: 'Image to PDF',
      description: 'Transform photos into polished PDFs with optional OCR text extraction',
      icon: Icons.image_rounded,
      route: '/resume-builder/image-to-pdf',
      gradientColors: [Color(0xFF448AFF), Color(0xFF7B2FBE)],
    ),
    ToolItem(
      name: 'Digital Signature',
      description: 'Draw, apply, and seal your signature onto any PDF document',
      icon: Icons.draw_rounded,
      route: '/resume-builder/digital-signature',
      gradientColors: [Color(0xFFFF2D78), Color(0xFFFF9100)],
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final screenWidth = MediaQuery.of(context).size.width;
    final bool isDesktop = screenWidth >= 820;
    final bool isTablet = screenWidth >= 560 && screenWidth < 820;

    return Scaffold(
      body: AnimatedGradientBackground(
        child: SafeArea(
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 1080),
              child: CustomScrollView(
                physics: const BouncingScrollPhysics(),
                slivers: [
                  // ── Brand Header & Hero CTA ─────────────────────────────
                  SliverToBoxAdapter(
                    child: Padding(
                      padding: const EdgeInsets.only(
                        top: 32,
                        bottom: 16,
                        left: 24,
                        right: 24,
                      ),
                      child: Column(
                        children: [
                          // Brand chip
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 20,
                              vertical: 9,
                            ),
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(30),
                              gradient: LinearGradient(
                                colors: [
                                  kAccentCyan.withValues(alpha: 0.15),
                                  kAccentViolet.withValues(alpha: 0.15),
                                ],
                              ),
                              border: Border.all(
                                color: kAccentCyan.withValues(alpha: 0.25),
                                width: 1,
                              ),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Container(
                                  width: 30,
                                  height: 30,
                                  decoration: BoxDecoration(
                                    shape: BoxShape.circle,
                                    gradient: const LinearGradient(
                                      colors: [kAccentCyan, kAccentViolet],
                                    ),
                                    boxShadow: [
                                      BoxShadow(
                                        color: kAccentCyan.withValues(alpha: 0.3),
                                        blurRadius: 12,
                                      ),
                                    ],
                                  ),
                                  child: const Icon(
                                    Icons.bolt_rounded,
                                    color: Colors.white,
                                    size: 17,
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Text(
                                  'DocuForge',
                                  style: GoogleFonts.outfit(
                                    fontSize: 21,
                                    fontWeight: FontWeight.w700,
                                    color: kTextPrimary,
                                    letterSpacing: -0.5,
                                  ),
                                ),
                              ],
                            ),
                          )
                              .animate()
                              .fadeIn(duration: 500.ms)
                              .slideY(begin: -0.25, curve: Curves.easeOutCubic),

                          const SizedBox(height: 18),

                          // Tagline
                          Text(
                            'Smart Document Suite',
                            style: GoogleFonts.outfit(
                              fontSize: isDesktop ? 36 : 30,
                              fontWeight: FontWeight.w800,
                              color: kTextPrimary,
                              letterSpacing: -1,
                              height: 1.15,
                            ),
                            textAlign: TextAlign.center,
                          )
                              .animate()
                              .fadeIn(delay: 150.ms, duration: 550.ms)
                              .slideY(begin: 0.15, curve: Curves.easeOutCubic),

                          const SizedBox(height: 8),

                          // Subtitle
                          const Text(
                            'Fast, private, and AI-powered resume & PDF workspace',
                            style: TextStyle(
                              fontSize: 15,
                              color: kTextTertiary,
                              height: 1.5,
                            ),
                            textAlign: TextAlign.center,
                          )
                              .animate()
                              .fadeIn(delay: 260.ms, duration: 550.ms)
                              .slideY(begin: 0.1),

                          const SizedBox(height: 18),

                          // Compact info chips
                          Wrap(
                            alignment: WrapAlignment.center,
                            spacing: 10,
                            runSpacing: 8,
                            children: const [
                              _InfoPill(
                                icon: Icons.layers_rounded,
                                label: '5 Tools',
                                color: kAccentCyan,
                              ),
                              _InfoPill(
                                icon: Icons.document_scanner_rounded,
                                label: 'OCR Enabled',
                                color: kAccentGreen,
                              ),
                              _InfoPill(
                                icon: Icons.lock_outline_rounded,
                                label: 'Local Privacy',
                                color: kAccentBlue,
                              ),
                            ],
                          )
                              .animate()
                              .fadeIn(delay: 350.ms, duration: 500.ms),

                          const SizedBox(height: 20),

                          // Primary CTA button
                          _PrimaryCtaButton(
                            label: 'Start with AI Resume',
                            icon: Icons.auto_awesome_rounded,
                            onTap: () => context.push('/resume-builder/ai-resume'),
                          )
                              .animate()
                              .fadeIn(delay: 420.ms, duration: 500.ms)
                              .scale(
                                begin: const Offset(0.95, 0.95),
                                curve: Curves.easeOutCubic,
                              ),

                          const SizedBox(height: 24),

                          // Gradient accent line
                          Container(
                            width: 60,
                            height: 3,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(2),
                              gradient: const LinearGradient(
                                colors: [kAccentCyan, kAccentViolet],
                              ),
                            ),
                          ).animate().fadeIn(delay: 480.ms).scaleX(begin: 0),

                          const SizedBox(height: 12),
                        ],
                      ),
                    ),
                  ),

                  // ── Balanced Tool Cards Layout ──────────────────────────
                  SliverPadding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 24,
                      vertical: 8,
                    ),
                    sliver: SliverToBoxAdapter(
                      child: isDesktop
                          ? Column(
                              children: [
                                _buildRow(context, [0, 1, 2], cardHeight: 192),
                                const SizedBox(height: 18),
                                _buildRow(context, [3, 4], cardHeight: 176),
                              ],
                            )
                          : isTablet
                              ? Column(
                                  children: [
                                    _buildRow(context, [0, 1], cardHeight: 196),
                                    const SizedBox(height: 18),
                                    _buildRow(context, [2, 3], cardHeight: 196),
                                    const SizedBox(height: 18),
                                    _buildRow(context, [4], cardHeight: 168),
                                  ],
                                )
                              : Column(
                                  children: [
                                    for (int i = 0; i < _tools.length; i++) ...[
                                      if (i > 0) const SizedBox(height: 16),
                                      SizedBox(
                                        height: 180,
                                        child: _buildToolCard(context, i),
                                      ),
                                    ],
                                  ],
                                ),
                    ),
                  ),

                  // ── Footer ──────────────────────────────────────────────
                  SliverToBoxAdapter(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 28),
                      child: Center(
                        child: Text(
                          'Built with Flutter Web & FastAPI',
                          style: TextStyle(
                            fontSize: 12,
                            color: kTextTertiary.withValues(alpha: 0.55),
                            letterSpacing: 0.5,
                          ),
                        ),
                      ),
                    ).animate().fadeIn(delay: 900.ms, duration: 700.ms),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildRow(
    BuildContext context,
    List<int> indices, {
    required double cardHeight,
  }) {
    return SizedBox(
      height: cardHeight,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (int i = 0; i < indices.length; i++) ...[
            if (i > 0) const SizedBox(width: 18),
            Expanded(child: _buildToolCard(context, indices[i])),
          ],
        ],
      ),
    );
  }

  Widget _buildToolCard(BuildContext context, int index) {
    final tool = _tools[index];
    final int delayMs = 90 * index;

    return FloatingWrapper(
      amplitude: 4.0,
      duration: Duration(seconds: 4 + (index % 2)),
      delay: Duration(milliseconds: 260 * index),
      child: GlassCard(
        onTap: () => context.push(tool.route),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Gradient Icon Container + Arrow
            Row(
              children: [
                Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(14),
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: tool.gradientColors,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: tool.gradientColors[0].withValues(alpha: 0.3),
                        blurRadius: 16,
                        offset: const Offset(0, 6),
                      ),
                    ],
                  ),
                  child: Icon(
                    tool.icon,
                    color: Colors.white,
                    size: 24,
                  ),
                ),
                const Spacer(),
                Container(
                  width: 30,
                  height: 30,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: Colors.white.withValues(alpha: 0.05),
                    border: Border.all(color: kGlassBorder),
                  ),
                  child: const Icon(
                    Icons.arrow_forward_rounded,
                    color: kTextTertiary,
                    size: 15,
                  ),
                ),
              ],
            ),

            // Fixed gap so all titles align on the exact same horizontal line
            const SizedBox(height: 22),

            // Tool Name
            Text(
              tool.name,
              style: GoogleFonts.outfit(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: kTextPrimary,
                height: 1.2,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),

            const SizedBox(height: 8),

            // Description
            Text(
              tool.description,
              style: const TextStyle(
                fontSize: 13,
                color: kTextTertiary,
                height: 1.4,
              ),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ],
        ),
      ),
    )
        .animate()
        .fadeIn(
          delay: Duration(milliseconds: 420 + delayMs),
          duration: 500.ms,
        )
        .slideY(
          begin: 0.1,
          curve: Curves.easeOutCubic,
        );
  }
}

class _InfoPill extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;

  const _InfoPill({
    required this.icon,
    required this.label,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 6),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        color: color.withValues(alpha: 0.08),
        border: Border.all(color: color.withValues(alpha: 0.22)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: color),
          const SizedBox(width: 6),
          Text(
            label,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w500,
              color: kTextSecondary,
              letterSpacing: 0.2,
            ),
          ),
        ],
      ),
    );
  }
}

class _PrimaryCtaButton extends StatefulWidget {
  final String label;
  final IconData icon;
  final VoidCallback onTap;

  const _PrimaryCtaButton({
    required this.label,
    required this.icon,
    required this.onTap,
  });

  @override
  State<_PrimaryCtaButton> createState() => _PrimaryCtaButtonState();
}

class _PrimaryCtaButtonState extends State<_PrimaryCtaButton> {
  bool _hovered = false;

  @override
  Widget build(BuildContext context) {
    return MouseRegion(
      cursor: SystemMouseCursors.click,
      onEnter: (_) => setState(() => _hovered = true),
      onExit: (_) => setState(() => _hovered = false),
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(28),
            gradient: const LinearGradient(
              colors: [kAccentCyan, kAccentViolet],
            ),
            boxShadow: [
              BoxShadow(
                color: kAccentCyan.withValues(alpha: _hovered ? 0.45 : 0.25),
                blurRadius: _hovered ? 24 : 16,
                offset: const Offset(0, 6),
              ),
            ],
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(widget.icon, size: 17, color: Colors.white),
              const SizedBox(width: 8),
              Text(
                widget.label,
                style: GoogleFonts.outfit(
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: Colors.white,
                  letterSpacing: 0.2,
                ),
              ),
              const SizedBox(width: 6),
              const Icon(
                Icons.arrow_forward_rounded,
                size: 16,
                color: Colors.white,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
