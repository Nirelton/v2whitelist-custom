@file:JvmName("ModeSwitchHelperKt")

package com.vlessforu.vpn.ui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val selectorShape = RoundedCornerShape(14.dp)
private val selectorLabels = listOf("", "", "", "")

@Composable
fun FourModeSwitchContent(
    modeIndex: Int,
    onModeSelected: (Int) -> Unit,
    modifier: Modifier
) {
    var selectedIndex by remember { mutableIntStateOf(0) }
    val colors = MaterialTheme.colorScheme
    val trackColor = colors.surfaceVariant.copy(alpha = 0.45f)
    val borderColor = colors.outlineVariant.copy(alpha = 0.35f)

    Surface(
        modifier = modifier.width(248.dp).height(34.dp),
        shape = selectorShape,
        color = trackColor,
        border = androidx.compose.foundation.BorderStroke(1.dp, borderColor)
    ) {
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val segmentWidth = maxWidth / 4f
            val animatedIndex by animateFloatAsState(
                targetValue = selectedIndex.toFloat(),
                animationSpec = spring(dampingRatio = 0.75f, stiffness = 400f),
                label = "mode_switch_slide"
            )

            Box(
                modifier = Modifier
                    .offset(x = segmentWidth * animatedIndex)
                    .width(segmentWidth)
                    .fillMaxHeight()
                    .clip(selectorShape)
                    .background(colors.primary)
            )

            Row(Modifier.fillMaxSize()) {
                selectorLabels.forEachIndexed { index, label ->
                    val selected = index == selectedIndex
                    val textColor by animateColorAsState(
                        targetValue = if (selected) colors.onPrimary else colors.onSurfaceVariant,
                        label = "mode_switch_label_$index"
                    )
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .clip(selectorShape)
                            .clickable { selectedIndex = index },
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = label,
                            color = textColor,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 9.sp,
                            maxLines = 1,
                            softWrap = false,
                            overflow = TextOverflow.Clip
                        )
                    }
                }
            }
        }
    }
}
