<!-- 该组件用于显示关于我们页面 -->
<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

/** 功能特性列表（i18n 键的后缀） */
const featureKeys = ['chat', 'notes', 'knowledgeBase', 'graph', 'review']
</script>

<template>
    <div class="about">
      <h1>{{ t('about.title') }}</h1>
      <!-- 内容与相关技术栈 -->
      <div class="content">
        <p>{{ t('about.desc') }}</p>
        <div class="skill">
            <h3>{{ t('about.stackTitle') }}</h3>
            <div class="example">
                <span>Vue3</span>
                <span>FastAPI</span>
                <span>LangChain</span>
                <span>MySQL</span>
                <span>Redis</span>
            </div>
        </div>
        <div class="use">
            <h3>{{ t('about.featuresTitle') }}</h3>
            <div class="say">
                <li v-for="key in featureKeys" :key="key"><span></span>{{ t(`about.features.${key}`) }}</li>
            </div>
        </div>
        <a href="https://github.com/yzw0422/rag_nodebook" class="home" target="_blank" rel="noopener noreferrer">
            <img src="../assets/layoutasideicon/ic_public_share.svg">
            {{ t('about.github') }}
        </a>

      </div>
    </div>
</template>

<style scoped lang="scss">
.about {
    width: 672px;
    height: 523px;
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
        width: 624px;
        height: 407px;
        background-color: var(--bg-card);
        border-color: var(--border-color);
        border-radius: 12px;
        border-style: solid;
        border-width: 0.666667px;
        color: var(--text-primary);
        padding: 24px;
        margin-top: 20px;
        box-sizing: border-box;
        p {
            width: 575px;
            color: var(--text-secondary);
            font-family: Noto Sans SC;
            font-size: 14px;
            line-height: 22.75px;
            margin: 0;
        }
        .skill {
            width: 514px;
            line-height: 25.6px;
            margin-top: 20px;
            h3 {
                width: 514px;
                color: var(--text-primary);
                font-family: Noto Sans SC;
                font-size: 15px;
                font-weight: 500;
                line-height: 20px;
                margin: 0 0 12px;
            }
            .example {
                width: 514px;
                color: var(--text-primary);
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                line-height: 25.6px;
                span {
                    width: 70px;
                    height: 24px;
                    background-color: var(--accent-soft);
                    border-radius: 9999px;
                    color: var(--accent);
                    font-size: 12px;
                    line-height: 16px;
                    text-align: center;
                    padding-top: 4px;
                    box-sizing: border-box;
                }
            }
        }
        .use {
            width: 514px;
            margin-top: 20px;
            h3 {
                width: 514px;
                color: var(--text-primary);
                font-family: Noto Sans SC;
                font-size: 15px;
                font-weight: 500;
                line-height: 20px;
                margin: 0 0 12px;
            }
            li {
                width: 514px;
                align-items: center;
                color: var(--text-secondary);
                display: flex;
                font-family: Noto Sans SC;
                font-size: 14px;
                gap: 8px;
                line-height: 20px;
                margin-bottom: 8px;
                span {
                    width: 6px;
                    height: 6px;
                    background-color: var(--accent);
                    border-radius: 9999px;
                    color: var(--text-secondary);
                    font-size: 14px;
                    line-height: 20px;
                }
            }
        }
        .home {
            width: 514px;
            align-items: center;
            color: var(--accent);
            display: flex;
            font-family: Noto Sans SC;
            font-size: 14px;
            gap: 8px;
            line-height: 20px;
            margin: 24px 0 0;
            text-decoration: none;
            img {
                width: 16px;
                height: 16px;
            }
        }
    }
}
</style>
