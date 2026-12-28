@file:JvmName("ModeSwitchHelperKt")

package com.vlessforu.vpn.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.LocalColorScheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.currentComposer
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign

private val selectorLabels = listOf("WARP", "BLACK", "WHITE", "AUTO")

/**
 * A single four-segment selector. The parent supplies the persisted mode and
 * the callback; this composable owns no duplicate selection state.
 */
@Composable
fun FourModeSwitchContent(
    modeIndex: Int,
    warpEnabled: Boolean,
    onModeSelected: (Int) -> Unit,
    modifier: Modifier,
) {
    // MaterialTheme is stripped from the target APK; read the same provided color scheme directly.
    val colors = currentComposer.consume(LocalColorScheme) as ColorScheme
    Row(modifier = modifier) {
        selectorLabels.forEachIndexed { index, label ->
            val enabled = index != 0 || warpEnabled
            val selected = modeIndex == index
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight()
                    .background(
                        if (selected) colors.primary else colors.surfaceVariant
                    )
                    .clickable(enabled = enabled) { onModeSelected(index) },
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    color = when {
                        !enabled -> colors.onSurfaceVariant
                        selected -> colors.onPrimary
                        else -> colors.onSurfaceVariant
                    },
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                )
            }
        }
    }
}
