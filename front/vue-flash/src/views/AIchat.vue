<script setup lang="ts">
import { ref } from 'vue'

const inputMessage = ref('')
const suggestions = ['今天天气怎么样？', '解释一下什么是大模型', '推荐几个学习AI的网站']

function useSuggestion(text: string) {
  inputMessage.value = text
}
</script>

<template>
  <div class="chat">
    <div class="welcome">
      <span class="avatar"><img src="../assets/AIchaticon/ic_gallery_discover.svg" alt="AI 助手" /></span>
      <h1 class="title">你好！我是你的AI助手，有什么可以帮你的？</h1>
      <div class="suggestions">
        <button
          v-for="suggestion in suggestions"
          :key="suggestion"
          class="suggestion"
          type="button"
          @click="useSuggestion(suggestion)"
        >
          {{ suggestion }}
        </button>
      </div>
    </div>
    <div class="composer">
      <textarea
        v-model="inputMessage"
        class="input"
        rows="1"
        placeholder="输入你的问题…"
      ></textarea>
      <button class="send" type="button" aria-label="发送">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 19V5M5 12l7-7 7 7"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </button>
    </div>
  </div>
</template>

<style scoped lang="scss">
.chat {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-height: 100vh;
  max-width: 900px;
  margin: 0 auto;
  padding: 0 24px;
  box-sizing: border-box;
}

.welcome {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  text-align: center;
  padding: 40px 0;
}

.avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  margin-top: 88px;
  border-radius: 20px;
  background-color: var(--accent-soft);
  box-sizing: border-box;

  img {
    width: 44px;
    height: 44px;
    object-fit: contain;
  }
}

.title {
  max-width: 640px;
  margin: 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--text-primary);
}

.suggestions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;

  .suggestion {
    border: 1px solid var(--border-color);
    border-radius: 999px;
    background-color: var(--bg-card);
    color: var(--text-secondary);
    font-size: 14px;
    line-height: 20px;
    padding: 9px 18px;
    cursor: pointer;
    transition:
      color 0.2s,
      border-color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--accent);
      border-color: var(--accent);
      background-color: var(--accent-active-bg);
    }
  }
}

.composer {
  position: relative;
  height: 90px;
  margin: 0 0 24px;
  border: 1px solid var(--border-color);
  border-radius: 24px;
  background-color: var(--bg-card);
  box-sizing: border-box;
  overflow: hidden;
  transition: border-color 0.2s;

  &:focus-within {
    border-color: var(--accent);
  }

  .input {
    display: block;
    width: 100%;
    height: 90%;
    box-sizing: border-box;
    padding: 16px 64px 16px 18px;
    border: none;
    outline: none;
    resize: none;
    background: transparent;
    font-family: inherit;
    font-size: 15px;
    line-height: 1.5;
    color: var(--text-primary);
    text-align: left;

    &::placeholder {
      color: var(--text-placeholder);
    }
  }

  .send {
    position: absolute;
    right: 12px;
    bottom: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border: none;
    border-radius: 50%;
    background-color: var(--accent);
    color: var(--text-on-accent);
    cursor: pointer;
    transition: background-color 0.2s;

    &:hover {
      background-color: var(--accent-strong);
    }

    svg {
      display: block;
    }
  }
}
</style>
