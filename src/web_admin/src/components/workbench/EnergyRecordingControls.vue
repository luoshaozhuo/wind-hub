<script setup lang="ts">
import { computed } from 'vue'
import { Download, RefreshLeft, VideoPause, VideoPlay, View } from '@element-plus/icons-vue'
import type { TrendRecordingControls } from '../../composables/useEnergyRecording'
import { maxRecordingMinutes } from '../../domain/waveRecording'

const hintOptions = {
  placement: 'bottom',
  effect: 'light',
  popperClass: 'recording-toolbar-hint',
  transition: 'recording-hint-instant',
  showAfter: 140,
  hideAfter: 0,
  enterable: false,
} as const

const props = defineProps<{ controls: TrendRecordingControls; statusHint?: string }>()
const { minutes, recording, reviewing, hasFrames, paused, confirming, canStart } = props.controls
const tone = computed(() =>
  recording.value ? 'recording' : paused.value || reviewing.value ? 'idle' : 'live',
)
const status = computed(() =>
  recording.value ? '录波中' : reviewing.value ? '录波回看' : paused.value ? '已暂停' : '采样中',
)
const actions = computed(() => [
  {
    label: paused.value ? '继续预览' : '暂停预览',
    icon: paused.value ? VideoPlay : VideoPause,
    disabled: recording.value || reviewing.value || confirming.value,
    run: props.controls.togglePause,
  },
  {
    label: recording.value ? '停止录波' : '开始录波',
    disabled: !recording.value && !canStart.value,
    run: recording.value ? props.controls.stop : props.controls.start,
  },
  {
    label: '下载录波 CSV',
    icon: Download,
    disabled: recording.value || !hasFrames.value || confirming.value,
    run: props.controls.download,
  },
  {
    label: reviewing.value ? '返回实时' : '查看上次录波',
    icon: reviewing.value ? RefreshLeft : View,
    disabled: recording.value || !hasFrames.value || confirming.value,
    run: props.controls.toggleReview,
  },
])
</script>

<template>
  <div class="energy-recording" role="group" aria-label="趋势录波">
    <el-tooltip v-bind="hintOptions" content="录波时长（分钟）">
      <span class="energy-recording-duration">
        <el-input-number
          v-model="minutes"
          aria-label="录波时长（分钟）"
          size="small"
          :min="1"
          :max="maxRecordingMinutes"
          :controls="false"
          :disabled="recording || confirming"
          step-strictly
        />
        <span class="app-caption" aria-hidden="true">min</span>
      </span>
    </el-tooltip>
    <div class="energy-recording-actions">
      <el-tooltip v-bind="hintOptions" :content="statusHint ?? status">
        <span class="energy-recording-status" :data-tone="tone" tabindex="0">
          <span class="energy-recording-status-label" role="status">{{ status }}</span>
        </span>
      </el-tooltip>
      <el-tooltip
        v-for="(action, i) in actions"
        :key="i"
        v-bind="hintOptions"
        :content="action.label"
      >
        <span class="energy-recording-action">
          <el-button
            text
            :icon="action.icon"
            :aria-label="action.label"
            :disabled="action.disabled"
            @click="action.run"
          >
            <span
              v-if="!action.icon"
              class="energy-recording-glyph"
              :class="{ 'is-stop': recording }"
              aria-hidden="true"
            />
          </el-button>
        </span>
      </el-tooltip>
    </div>
  </div>
</template>

<style scoped>
:global(.el-popper.is-light.recording-toolbar-hint) {
  --el-popper-bg-color-light: var(--app-bg-surface);
  --el-border-color-light: var(--app-border);
  color: var(--app-text-primary);
  box-shadow: var(--el-box-shadow-light);
}
:global(.recording-toolbar-hint.recording-hint-instant-leave-active) {
  visibility: hidden;
}

.energy-recording,
.energy-recording-duration,
.energy-recording-actions {
  display: flex;
  align-items: center;
  gap: var(--app-space-1);
}
.energy-recording {
  flex-wrap: wrap;
}
.energy-recording-duration .el-input-number {
  width: calc(var(--app-control-height) * 1.4);
}
.energy-recording-actions {
  padding-inline: var(--app-space-1);
  border: var(--app-line-thin) var(--app-border);
  border-radius: var(--app-control-radius);
  background: var(--app-bg-subtle);
}
.energy-recording-actions .el-button,
.energy-recording-status {
  width: var(--app-control-height);
  height: var(--app-control-height);
  padding: 0;
}
.energy-recording-actions .el-button {
  font-size: var(--app-font-panel-title);
}
.energy-recording-action,
.energy-recording-status {
  display: grid;
  place-items: center;
}
.energy-recording-status {
  position: relative;
  color: var(--app-text-muted);
}
.energy-recording-status-label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.energy-recording-status::before,
.energy-recording-glyph {
  display: inline-block;
  border-radius: var(--app-radius-circle);
  background: currentColor;
  width: 0.5rem;
  height: 0.5rem;
}
.energy-recording-status::before {
  content: '';
}
.energy-recording-status[data-tone='live'] {
  color: var(--el-color-success);
}
.energy-recording-status[data-tone='recording'],
.el-button:not(.is-disabled) .energy-recording-glyph {
  color: var(--el-color-danger);
}
.energy-recording-glyph.is-stop {
  border-radius: 0.1rem;
}
</style>
