<!-- 该组件用于显示设置页面 -->
<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useThemeStore } from '../stores/theme'
import { setLocale, type Locale } from '../i18n'
import iconSun from '../assets/settingicon/ic_public_brightness.svg'
import iconMoon from '../assets/settingicon/ic_public_donotdisturb.svg'
import iconTranslate from '../assets/settingicon/ic_public_translate_c2e.svg'

const { t, locale } = useI18n()
const themeStore = useThemeStore()

/** 选择语言 */
function selectLanguage(lang: string) {
  setLocale(lang as Locale)
}
</script>

<template>
  <div class="set">
    <h1>{{ t('settings.title') }}</h1>
    <div class="content">
      <!-- 主题设置项 -->
      <div class="row">
        <div class="row-icon">
          <img :src="themeStore.isDark ? iconMoon : iconSun" alt="">
        </div>
        <div class="row-text">
          <p class="row-title">{{ t('settings.theme') }}</p>
          <p class="row-desc">{{ themeStore.isDark ? t('settings.darkMode') : t('settings.lightMode') }}</p>
        </div>
        <button
          type="button"
          class="switch"
          :class="{ on: themeStore.isDark }"
          :aria-label="themeStore.isDark ? t('settings.switchToLight') : t('settings.switchToDark')"
          @click="themeStore.toggle"
        ></button>
      </div>
      <!-- 语言设置项 -->
      <div class="row">
        <div class="row-icon">
          <img :src="iconTranslate" alt="">
        </div>
        <div class="row-text">
          <p class="row-title">{{ t('settings.language') }}</p>
          <p class="row-desc">{{ t('settings.languageDesc') }}</p>
        </div>
        <div class="seg">
          <button type="button" :class="{ active: locale === 'zh-CN' }" @click="selectLanguage('zh-CN')">
            {{ t('settings.languageZh') }}
          </button>
          <button type="button" :class="{ active: locale === 'en-US' }" @click="selectLanguage('en-US')">
            {{ t('settings.languageEn') }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.set {
  width: 672px;
  box-sizing: border-box;
  margin-left: 422px;
  margin-top: 32px;

  h1 {
    font-family: Noto Serif SC;
    font-size: 24px;
    font-weight: 500;
    color: var(--text-primary);
    margin: 0;
  }

  .content {
    width: 100%;
    box-sizing: border-box;
    background-color: var(--bg-card);
    border-color: var(--border-color);
    border-radius: 12px;
    border-style: solid;
    border-width: 0.666667px;
    color: var(--text-primary);
    margin-top: 20px;
    overflow: hidden;
  }

  .row {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 20px 24px;

    &:not(:last-child) {
      border-bottom: 1px solid var(--border-color);
    }

    .row-icon {
      width: 36px;
      height: 36px;
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 10px;

      img {
        width: 20px;
        height: 20px;
        object-fit: contain;
        filter: var(--icon-secondary);
      }
    }

    .row-text {
      flex: 1;
      min-width: 0;

      .row-title {
        font-family: Noto Sans SC;
        font-size: 15px;
        line-height: 20px;
        color: var(--text-primary);
        margin: 0;
      }

      .row-desc {
        font-family: Noto Sans SC;
        font-size: 13px;
        line-height: 18px;
        color: var(--text-secondary);
        margin: 4px 0 0;
      }
    }

    .switch {
      width: 44px;
      height: 24px;
      flex-shrink: 0;
      border-radius: 9999px;
      background-color: var(--switch-track);
      border: none;
      padding: 0;
      position: relative;
      cursor: pointer;
      transition: background-color 0.2s;

      &::after {
        content: '';
        width: 20px;
        height: 20px;
        border-radius: 50%;
        background-color: var(--switch-knob);
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);
        position: absolute;
        top: 2px;
        left: 2px;
        transition: left 0.2s;
      }

      &.on {
        background-color: var(--switch-track-on);

        &::after {
          left: 22px;
        }
      }
    }

    .seg {
      flex-shrink: 0;
      display: inline-flex;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      overflow: hidden;

      button {
        font-family: Noto Sans SC;
        font-size: 13px;
        line-height: 16px;
        color: var(--text-secondary);
        background-color: var(--bg-card);
        border: none;
        padding: 6px 14px;
        cursor: pointer;
        transition:
          background-color 0.2s,
          color 0.2s;

        & + button {
          border-left: 1px solid var(--border-color);
        }

        &:hover {
          color: var(--accent-bright);
          background-color: var(--bg-hover);
        }

        &.active {
          background-color: var(--accent-bright);
          color: var(--text-on-accent);

          &:hover {
            background-color: var(--accent-bright);
          }
        }
      }
    }
  }
}
</style>
