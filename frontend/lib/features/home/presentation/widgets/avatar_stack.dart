import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Descriptor for a single traveler avatar in [AvatarStack].
class AvatarItem {
  final String? imageUrl;
  final String displayName;

  const AvatarItem({
    this.imageUrl,
    required this.displayName,
  });
}

/// Reusable avatar stack widget showing overlapping traveler profile pictures
/// (network URL, asset path, or initials fallback when no photo is set).
class AvatarStack extends StatelessWidget {
  final List<String> avatarPaths;
  final List<AvatarItem>? items;
  final double size;
  final double overlap;
  final Color borderColor;
  final double borderWidth;

  static const List<Color> _fallbackColors = [
    Color(0xFF004E64),
    Color(0xFF0D9488),
    Color(0xFFF59E0B),
    Color(0xFF6366F1),
  ];

  const AvatarStack({
    super.key,
    this.avatarPaths = const [],
    this.items,
    this.size = 24.0,
    this.overlap = 8.0,
    this.borderColor = Colors.white,
    this.borderWidth = 1.5,
  });

  List<AvatarItem> get _resolvedItems {
    if (items != null) return items!;
    return avatarPaths
        .map((path) => AvatarItem(imageUrl: path, displayName: '?'))
        .toList();
  }

  @override
  Widget build(BuildContext context) {
    final resolved = _resolvedItems;
    if (resolved.isEmpty) {
      return Container(
        width: size,
        height: size,
        decoration: const BoxDecoration(
          color: Color(0xFF004E64),
          shape: BoxShape.circle,
        ),
        child: Center(
          child: Icon(Icons.person, size: size * 0.58, color: Colors.white),
        ),
      );
    }

    return SizedBox(
      height: size,
      width: size + (resolved.length - 1) * (size - overlap),
      child: Stack(
        children: List.generate(resolved.length, (index) {
          final item = resolved[index];
          return Positioned(
            left: index * (size - overlap),
            child: _buildAvatarCircle(
              item: item,
              fallbackColor: _fallbackColors[index % _fallbackColors.length],
            ),
          );
        }),
      ),
    );
  }

  Widget _buildAvatarCircle({
    required AvatarItem item,
    required Color fallbackColor,
  }) {
    final url = item.imageUrl?.trim() ?? '';
    final String initial = item.displayName.trim().isNotEmpty
        ? item.displayName.trim()[0].toUpperCase()
        : '?';

    Widget buildInitialFallback() {
      return Container(
        width: size,
        height: size,
        color: fallbackColor,
        alignment: Alignment.center,
        child: Text(
          initial,
          style: GoogleFonts.inter(
            fontSize: size * 0.44,
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
      );
    }

    Widget content;
    if (url.startsWith('http://') || url.startsWith('https://')) {
      content = Image.network(
        url,
        width: size,
        height: size,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => buildInitialFallback(),
      );
    } else if (url.startsWith('assets/')) {
      content = Image.asset(
        url,
        width: size,
        height: size,
        fit: BoxFit.cover,
        errorBuilder: (_, _, _) => buildInitialFallback(),
      );
    } else {
      content = buildInitialFallback();
    }

    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(
          color: borderColor,
          width: borderWidth,
        ),
      ),
      child: ClipOval(child: content),
    );
  }
}
