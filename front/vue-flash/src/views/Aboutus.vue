<!-- 该组件用于显示关于我们页面 -->
<script setup lang="ts">

</script>

<template>
    <div class="about">
      <h1>关于我们</h1>  
      <!-- 内容与相关技术栈 -->
      <div class="content">
        <p>
          云笺集是一个智能笔记与知识管理平台，结合 AI 大模型与知识图谱能力，帮助你更好地记录、整理和回顾知识。
        </p>
        <div class="skill">
            <h3>技术栈</h3>
            <div class="example">
                <span>Vue3</span>
                <span>FastAPI</span>
                <span>LangChain</span>
                <span>MySOL</span>
                <span>Redis</span>
            </div>
        </div>
        <div class="use">
            <h3>功能特性</h3>
            <div class="say">
                <li><span></span>AI 智能对话</li>
                <li><span></span>笔记管理</li>
                <li><span></span>知识库管理</li>
                <li><span></span>知识图谱</li>
                <li><span></span>间隔回顾</li>
            </div>
        </div>
        <a href="https://github.com/yzw0422/rag_nodebook" class="home" target="_blank" rel="noopener noreferrer">
            <img src="../assets/layoutasideicon/ic_public_share.svg">
            GitHub仓库
        </a>

      </div>
    </div>
</template>

<style scoped lang="scss">
.about {
    width:672px;
    height:523px;
    margin-left:422px;
    margin-top:32px;
    h1 {
        font-family: Noto Serif SC;
        font-size: 24px;
        font-weight: 500;
    }
    .content {
        width:624px;
        height:407px;
        background-color: #fff;
        border-color:#eaeaea;
        border-radius:12px;
        border-style:solid;
        border-width:0.666667px;
        color:#111;
        padding:24px;
        margin-top:20px;
        p {
            width:575px;
            height:46px;
            color:#787774;
            font-family:Noto Sans SC;
            font-size:14px;
            line-height:22.75px
        }
        .skill {
            width:514px;
            height:56px;
            line-height: 25.6px;
            margin-top:20px;
            h3 {
                width:514px;
                height:20px;
                color:#111;
                font-family:Noto Sans SC;
                font-size:15px;
                font-weight:500;
                line-height:20px;
                margin:0px 0px 12px;
            }
            .example { 
                width:514px;
                height:24px;
                color:#111;
                display:flex;
                flex-wrap:wrap;
                gap:8px;
                line-height:25.6px;
                span {
                    width:70px;
                    height:24px;
                    background-color:#e1f3fe;
                    border-radius:9999px;
                    color:#1f6c9f;
                    font-size:12px;
                    line-height:16px;
                    text-align:center;
                    padding-top:4px;
                }
            }
        }
        .use {
            width:514px;
            height:164px;
            margin-top:20px;
            h3 {
                width:514px;
                height:20px;
                font-family:Noto Sans SC;
                font-size:15px;
                font-weight:500;
                line-height:20px;
                margin:0px 0px 12px;
            }
            li {
                width:514px;
                height:20px;
                align-items:center;
                color:#787774;
                display:flex;
                font-family:Noto Sans SC;
                font-size:14px;
                gap:8px;
                line-height:20px;
                margin-bottom: 8px;
                span {
                    width:6px;
                    height:6px;
                    background-color:#1f6c9f;
                    border-radius:9999px;
                    color:#787774;
                    font-size:14px;
                    line-height:20px;
                }
            }
        }
        .home {
            width:514px;
            height:20px;
            align-items:center;
            color:#1f6c9f;
            display:flex;
            font-family:Noto Sans SC;
            font-size:14px;
            gap:8px;
            line-height:20px;
            margin:24px 0px 0px;
            text-decoration: none;
            img {
                width:16px;
                height:16px;
            }
        }
    }
}
</style>
