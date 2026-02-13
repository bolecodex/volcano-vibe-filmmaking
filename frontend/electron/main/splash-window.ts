/**
 * 启动画面窗口
 *
 * 在后端启动期间显示加载进度
 */

import { BrowserWindow } from 'electron';
import { is } from '@electron-toolkit/utils';

export class SplashWindow {
  private window: BrowserWindow | null = null;

  /**
   * 创建并显示启动画面
   */
  create(): void {
    this.window = new BrowserWindow({
      width: 400,
      height: 300,
      frame: false, // 无边框
      transparent: true, // 透明背景
      resizable: false,
      movable: false,
      center: true,
      alwaysOnTop: true,
      skipTaskbar: true, // 不显示在任务栏
      webPreferences: {
        nodeIntegration: false,
        contextIsolation: true
      }
    });

    // 加载启动画面 HTML (内联方式)
    this.window.loadURL(
      `data:text/html;charset=utf-8,${encodeURIComponent(this.getSplashHTML())}`
    );

    this.window.once('ready-to-show', () => {
      this.window?.show();
    });
  }

  /**
   * 更新启动进度消息
   */
  updateMessage(message: string): void {
    if (this.window && !this.window.isDestroyed()) {
      // 转义单引号
      const safeMessage = message.replace(/'/g, "\\'");
      this.window.webContents
        .executeJavaScript(`document.getElementById('message').textContent = '${safeMessage}';`)
        .catch(() => {});
    }
  }

  /**
   * 关闭启动画面
   */
  close(): void {
    if (this.window && !this.window.isDestroyed()) {
      this.window.close();
    }
    this.window = null;
  }

  /**
   * 获取启动画面 HTML
   */
  private getSplashHTML(): string {
    // 80x80 logo base64
    const logoBase64 = 'iVBORw0KGgoAAAANSUhEUgAAAFAAAABQCAYAAACOEfKtAAAABGdBTUEAALGPC/xhBQAAACBjSFJNAAB6JgAAgIQAAPoAAACA6AAAdTAAAOpgAAA6mAAAF3CculE8AAAAhGVYSWZNTQAqAAAACAAFARIAAwAAAAEAAQAAARoABQAAAAEAAABKARsABQAAAAEAAABSASgAAwAAAAEAAgAAh2kABAAAAAEAAABaAAAAAAAAAEgAAAABAAAASAAAAAEAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAUKADAAQAAAABAAAAUAAAAADC2iFMAAAACXBIWXMAAAsTAAALEwEAmpwYAAACymlUWHRYTUw6Y29tLmFkb2JlLnhtcAAAAAAAPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyIgeDp4bXB0az0iWE1QIENvcmUgNi4wLjAiPgogICA8cmRmOlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1ucyMiPgogICAgICA8cmRmOkRlc2NyaXB0aW9uIHJkZjphYm91dD0iIgogICAgICAgICAgICB4bWxuczp0aWZmPSJodHRwOi8vbnMuYWRvYmUuY29tL3RpZmYvMS4wLyIKICAgICAgICAgICAgeG1sbnM6ZXhpZj0iaHR0cDovL25zLmFkb2JlLmNvbS9leGlmLzEuMC8iPgogICAgICAgICA8dGlmZjpZUmVzb2x1dGlvbj43MjwvdGlmZjpZUmVzb2x1dGlvbj4KICAgICAgICAgPHRpZmY6UmVzb2x1dGlvblVuaXQ+MjwvdGlmZjpSZXNvbHV0aW9uVW5pdD4KICAgICAgICAgPHRpZmY6WFJlc29sdXRpb24+NzI8L3RpZmY6WFJlc29sdXRpb24+CiAgICAgICAgIDx0aWZmOk9yaWVudGF0aW9uPjE8L3RpZmY6T3JpZW50YXRpb24+CiAgICAgICAgIDxleGlmOlBpeGVsWERpbWVuc2lvbj41MTI8L2V4aWY6UGl4ZWxYRGltZW5zaW9uPgogICAgICAgICA8ZXhpZjpDb2xvclNwYWNlPjE8L2V4aWY6Q29sb3JTcGFjZT4KICAgICAgICAgPGV4aWY6UGl4ZWxZRGltZW5zaW9uPjUxMjwvZXhpZjpQaXhlbFlEaW1lbnNpb24+CiAgICAgIDwvcmRmOkRlc2NyaXB0aW9uPgogICA8L3JkZjpSREY+CjwveDp4bXBtZXRhPgpauS/EAAAoOklEQVR4Ae18B5gc5X3+O2Vne9+93qukkw4VkARCQhK9GoOFiW0cE3cIJvjvYMcPRXES27FxYkzAptmUADbYcYQQRYAQoAJIp34n3el6b9v77uxO3jmQQ7AEWCbo/zzRp2c0s23mm3d+9f39vgNOjpMInETgJAInETiJwEkETiJwEoGTCJxE4CQCHzcCwsd9wQ+4nj6fI3PSeKxv/1+PI5M9oZO8+W9uuWLJ6Uu+UltXYYrFMnI6X4DJaspLgpiXODNBEDRRFDRJEmE0yaokKhtmz66764RO+p2Ln3AA16z58vwVC1e9Hp1SbBaTHU67EctXzIbZZKIoihBE/q9vgn4MZIQMFD8mTCZxrsPhmD7RIMonegKJcOH6cEo1Oqp8u+vLS+r3vHzQ8bu7IzDKFhhkGbJsgCxJ3MsoSDlYGkSs+uy84hde330l537viZ7/CQXQVtLgD2YKl/QNjvQvLpP6RJtQ1TvVBznqgJnASfwnSwYYFG6SjFghixUr52I4mITZafkUwbuP2wm1kycUQKfNuVI0+kre3Ddc8sbe/kab0QSTaoBVDEERjJAEmcAplD6Jykz9dZvhqrRh56EAFreUnnbLXY/U/OMNn+87kVJ4QgG0yaVXRcPqnv7enjsVSSp2u8y3WYxOS4LGThINULgZKYEQJWh5YHbrPKQzaeztSeGSsxqc85vLzyd4vziRAPKxnphhtdYWWxxFZ/uc5t8mws8/JMp9mwtqTsqqeSRzKtIqt1wGqUwKajaBaF7AnNMa0UHpG42ICKVElPl8n+DsT6gjPGEA2kvLV2RF2d03fvA7RZXn9BhNFb+HaDRqeYoarZpW0KBSEtOEJ8mwpuDxoLG5CJsODiLO7+wfSsPj9yxd+6+/qj4xIvD2VU8YgGbRfmUykRyNBQMbCnmtX5NNpXkKk4YCNElDXuQrTYNcIIh0JpVzqpHKhnB4NElQC9jTE4DF7nPNmtV63v9BAMt8VrNrVYnbf1tw9LWrk/Gh7wiSs5C2ViDhqETKWo6MrQIxewlC9mLEHOWYf2o59nePI54zI8vwunsyhMmEAJ/fTm+89oQJwglxIm5fydK8aCqaCPZfVN50/uxc3rjE4qsXCw47pY8ORI/7DAYUDBIEHjv53rzZbjz8RA80kxcq7WEgpWHfUBJLipxL/uFnp9Te+g30nAhJPCEAWmy2SzM55KOJxGoIsr2yuky6/svLISl0HMgyddPTNwoVVViiU8nEc7BSvdsJmMVfAagaHYyMnXy9us7rqKn26mr88/8jAHocHrf7ApNN/lHvgUM/drirL7ZWa4+mQkEYGLZApAfRweNe1pFkBjJrVhX29Y8hmhFRzNcqY8I8pbArpGKI73lLbHpWoocz2pq1d9vyo7Jdk50uOWuuoPspNmSSHi2dtAjxjGgsSJmCpoY1IT6Sx+SQiuGxp154Kni84H/sIYDJ23p2c+P8jYKQu2V8eOAlRfL8lVnyfS2fzc8EznraJlJldTHUKHVZixk33341Xm3bhxc7JHjL61EwWSDaTbC4bfj8aS6c7osk2wci1/V0T5dMx8PLnIqj0agp/oJqcKkZSIVsDrl4CtloDslwEslgmFIdhaDGkwapMCUrpr1Ga/4Fm1155s6nvjP4p4D5sauw0+65JJZ0iNlU+PtGQ/n3JR0oCp1iJCi6/RNJGuiSx6ESQF9FMTwuC9o6w5CtdcgxO9EEqjbySOVz2DucxDk1XkuRI3OTf2nLz4otwmiR03i2lpfMPIWgZrPI5OjbMyoKemiUySASSiI4kcJ0b8jS2zlaPdwbqI6N5y8T4+Jt3778zoeLvdZ//uaDX/pQUvkxA1hstVs9l4pa/t+Hh3vXWYy2ZW63929kWSHb8jbjokueQBB1YPOahKaWRkwHpjESM8LtdCIvKNCYmRQIYraQR3dUwySDaoOMer+zcHHfQOiUjm5ViUYgRCN5JBIppKNJqJEkCok8xEyeMaYKr8uM8jIzVl06DzJz7YO7B/Hmls7icMB8s8eqrLz/W09e/eU7ruqbeZLv89/HCqDJ51tsczlqrDKu7Upte73Ec67XarATM+a9uurq4L2zzQBqsmLB/Hrs7ToEUbZBIkNTEGXSW5RSXQYHI06paeyZTGOR12ZJJvKV5UU+i5YvCFKFQaNkC7kcQUxlkU3kkI6ryEQTCE1EMd4fwmubuxD+z31wee1YurwO19ywGi//7i2Egupiu1N+5O7r7r7w+nuuj78PfvhYAfTaHJeqWZM0PRm4v6760mmTaJtlKjhmAJEKDFlmgKH/4L8MA2pbSQkayg349XOTEG01UCkpGmecZ6AtyTpPqNBnA7snczijwiJmEvHm2lJrsmtkXIhEsohEC1oknBXiMRXZMMGLJyHRHuqcY22jD7PnlKKgFTA8MoWXn9+L9v0OXHHVaXjlsT2Q49YzRW/NF3n6O98PQJ3w/ViGz9dsdzirflxeUu2z240+UbRUSRm3xSTY6H3J+5GukqmaMj2xzsLkSaI2LZ2LhhoBDz8/BENRPUSTEfwyN9pB0l0zcaIiIkdRW1zGGDIXM5gNpn3BpDrmdFpLvB67WOR1CsXFLpSUO1FS6oTdqlASM+jrm8DevT3oOjwKl9OE5SvnUDKzmJwcRU1FGWJ9KTisVn9rzSUPbe54ivnl0cfHJoGSVLTY569svPX2v9Bmzy3Gg/e8IPz+3kOwmh009QVKEydI36Ezz/qBaixgXosXu7rGwVuB02iASlD1wFrkltelVY9yKEEJhjQHgmmc6jCIqVy2qqrYnJ4KxA3T01kEA6lCkuqbTKWEQlYSTAXA4RFRVdcAg2E2JsaDONDWi3VP7sAFFzbzPSNiYxkkqe5qSqgudUteTmjs6PDx+sf64KN+32LxXGA2usRXN29XD+71SO1vjMCt+GASzASCxp1OQaQE6mqse1nBb0ZDmQU/e2oIoqMEBaosA0NmKnQuOsbcy9wEqrpKj7x/MoMlxTYMTYUcSjh/14ZXOoc9JlI+bvtSh8Vc77aayrMZWKJTUbmvZ0KYGD2MWDgHt8+ApYubYVrqwJZXtuCyTy7ByK4eGFQjNFWU04Y8g9Njj48FwJaWNTaj6Dw/Mp3Dr+7dIlupoqX2JjgMdAz8N1Pz0KWL86Rlm1FPR5VHyyTjXbFgslGQjWKWqktelRLIz/U4cWajOBFwleo/lcwhq1lJhWWsrqKioU9cedF/ZkYHLvabpaskUWriI5FlSbok+iAW6pFXC4hOx3Fo7yhe27QHDoZKF1w5D2ODYUQOFuC0KYytVMMZy5vNM7z3MTD8WACsrSr5RDxin3PZlatQWW7Vdm3vEd58M0TCwEp1ZM2DYYxA6dMlUCYgCu2a0Zpp37Kt7asuQ+ZJJR4tL4ilBIogM0NhdEMgCTUlUjVwz+MoH8pItIAKh1XafXiwKTXefc34ZGxxMpMdEKOYVpN02cmoScpn3Py53+02u6qr3FLTvDKctuIyPLeujeqexvCOKPkzEVljDv4aj1WVY6uIXecx8PvfU+Gvf/0e95xFlWddsPqU8p/88PHrkiaXdOrCcs3rM6PzwDDmLKazsHKytGE6ALr0aQKDXZ37yysIxqMPPXbPt7dd8unvvu5D/OoRvi8SLF2N9b1opDqTbCgo3FMMcnwIB6iSp832Ca/vHbQWel980I41D28eTWlt9y3SnQDD9c3Ssua3zIKccgOpKskgLff5lDWLT6ud/4krVwqb1/fNSJ9FMvLhaLAXW3acre8c/vaYrPdHLoEvbuuZt79v4FqnrFy8ZH59kyir2UxCkvJRI3546zP0AQL8Hif+6ptLoVitM8SpHjTrm65isiJjOprJrHth64v6U0+lohv85vDVQzGmXt5S5AkgfQglkOqoB+B69iJzI5jTGQnMdlFVaj/nx7+bc2v7Uy16lPPuoW7tRIxv6Nsgty2n46afJuZEb37r9fa1oZ15mLN8mEYF7loFqRi5xwFj5dq1a0VutBd/PD4yAF989dV50aR04+jIyJWL51a6GJDBSknZ/tYBKRIwSl5XPJTIhuKGqLM83lUQ77v5FQgKLaAewtDzihqliiBqNhnWOvuhrSOxw/p0e4c6Xm9ucYaM0Wl3VqqkXeJ3qOIFgqbbQx08mXsDtzSBHSE0DSWeeeecVbqg/Sm8+ce3/D/fqViTkXyKa2623YzUQAwWqwMpYwJ1S4tx6MUQnA6jac3ta2QC+N6HMXOiPxvAJ5+81yn7Gm8cmkp/w+sp9a5orWSaZEAklpm50T3tAwTPUbj4/OZ1TYuKQs89tPvGfRviMCcdkLN6VsEnTgD1HFh3Dg6/m1ygtmX7U1el9Bn27d40OHf2qW94C+ELh5n7GkTLjL3UuxQEQ4EPQYCRm8LXFG5MRNJoqSk1VFZPXsKfvy+ALS0rbctbz3y0ulB/+YHXonC4fYglApi12oOx3gAyQ3k0fKm4wtZd0shztevzee/QA4LjHk8+/eTqtKFx49Sk9vf19U3eFYtbmOwDL7f1oH8kqKVIeva1x+CSnNprLx087eE7N180sCcEr8UBm6JQQlnCNCiwUWVs7ERwGI3w++lQzMmX3zUpLZcOPFNmikNjgpvXpY9qTpEjgHQ8lEAKMkwsAej7cIZOhg+jziVfdvpNT+qEwlHH1762tugfb/2HR1u9Cy/v35yC013EcCgJ7ykKPNUW9G2KwukXUbnY62nb3vn1o56Ebx6XBK5cuca2+qqr/m7/oPkmh8NgvmJlI0XdgZd2dCA4HcT8WXWYVVEsdHb3IjwCxBPT4mRosMUIO2qFKtgZhuhhyEzHAY9nGGgathlpcghT/aOHd7x7wmM9+1+qmlcSU2Jhe1au4PcorbojIYCKDiDFwEzvrFAE8zAgk8yjrsw755x51tbtR5HCe3/5yJIFzfPvwYhzYfvWYRSVFiEWicNYomLpJY146cEOWDQjvC1mjAWDiATSK1euXGvavHlt+t3z0o//ZAlcdtmNzY0rLn96cCr/3eoKn/kLly5EP+mhXzy/EzmmWOetaMWsKh/PnMe+A30wamJCNYSvjqaHVllEbbtbdsFisMIqm2c2G/f6ZiX75GBSr5oKOx944BuE/b/H3r1vdWua+pYnw1YYNUcJo0PVnwFDXCOlzkoE7TzwUgRrzSp6SBhMa2aZTM/S/z4LsGjRIsNLL2278dwzVz+nTDgXjm0PoaKyFJIpi7w9hXO+MBs7NgzAHCb/7ZOhlIqYHosw9Su4W9w+67vPdeT4T5LABRfecJbV3/yrqbhQ+9WrTkVjTTHuf3orbZCEs+bWoMpnn0nFeoaZZbjtWl/HhOCz+gOx2Hjf4pp5WVOqxGnL2hjSEgCquoGRsUwnorMrugOx+i2IqKFXODl+4X+MQiQaf6bYEDl7LJJA3mdjHkwbSNtHKwC7uQC/leaAfN8m2sBwXwKVwc5xdyz4hwfxyguvzKqsq/qB1+y7/PCrY5jq0lBc4WPuG0XMxtLAZ2Zj38tdQD8DcyWDplU2jAxOYF5TC/aEAhkxXcj9jxm98+JDAzjr9BsvEbXyhyTN6L3hC8ugZVX88MGNmL+gCrN9PvidZkzH0zjY2YmWxmotOhUTokM08olsZTzq3CxqDq1I8ltNVDn2qc2EHzqAuuGfSeGo0pqrkJuYnth6tImODXa/WOsqScrTk5ZCYxnB16WuAK+VSsST7CNFlQok4UiFDpdNdz3Qv2fLEz/81T1Da9auVW755JqvVZaU/10+LZQc2jKsMy0orTaBKR3yPMfqT83Cvte6ETlMk2DIoniRC8EwbXWJi2k6c+OIduiu576hhz5/ND4UgC0t11yaKTge9Xl9ztu+uRwH9o/g2X2DOGtpI3wGM3xeB/Yf6sZkOIFzz1iIcq9FeGEDccga4SnPZ60VZjHfD5MpZQazMtoN3esq3AigDqYgweBhDGdM9B5s273/j2bJN7r3vtBZ2TB3vyc4sWRSyMJmszP8YXVuPI4wb9appndX5kK/SG574Tf33PfPEf0cr296fUldQ/P37DbHeSEWoEb6aOesHjopA0a7Q3DUmjDvjFLsfrEb8UM5gifDstAKxVPAVGcOK66ci63bJ6jiuY083Xu1Qr/EBzuRuuZzT2UJ8kFSQ86b//ZMbNy0H+39cSyeNwvWnIjG2mKsf2UnKj1mrLngTDLAaYxNBycPHRz2lpcXiZ+7Yf60atEMz95+QJZ6zbrf4EUJHjeR1JXOrEgMoO1FRiSE8KtPb/3RUZ8056rmE8FnymyxJWN0EmooAWsshMpUqKNUyv1E3P/Wb+64428T+k2tX7++sWlW49+4LN6/FLIWaz8jgUKa17BbSe8bEJiaRsUiCyqq7Gh7bgjZCSMM1gIc9TnYyqzY8nw7Lv/KIoTSebLhoYmc2P1b/bxHG+8rgTU1K0sUqeohyVzq/+ubzsZLTLp7+sZQ2dhAIjKKutlz8ciTz2HlkkVYcUYDduw5pO3b1f2z5qqSULzPeHuVsZgMb7efHKYQHtMT3RDLlLR5VF29XU2P/fTc18CMwmR3IBwPbz7aJI+8NzJy+LnK8qbvzYuMChWZRE9JOnRnuG3LY//y4L/O1C8eX79+VnN9/Vf9Lu9n80mbv+dgkEWRFEWfpIWJPGBKRa4Qwaylblh4/T2v90PMMtKRQrA2SPAU+fDiup04+4r58FQ58OILw3xq6Xt+dNe3h4/M4b379wNQsJhMP8iLlpZPf+5MTE0GcKBjAA2NtWR2s2hdNhv3P7oOn7liFRY0l+GBJzYm3tzWdst/PHDbT//puw/fKqWKhMHJfoS7E4pNdMNbQY65dILtGjp1RaZDMr1d2yCAKUrjkLE8NHhw5I33TvDdr3v2bzngrW/9dXH/tq7h/fvuXv/cr6b0z+996KH6OS3zr7O4vddmC1Z324EEKfwYbaQdFpPusLjlsrA7JMypLyJpkMTBtjBDn1IExAkUzzVzOgZsWr8PZ1wwC7OXleONN0cwNhHefWDXzp++ew7vPaYJP/qoLl+yymgq29iw4BT52huuxH2/eBZzFtRhciyIa65chvt/sxnXrDkPTXUePPLr5+KHuiM3Pv2Lv/7lTm2n4Ykvvvn7Wuu8ixdc5CPFFMeOp8I4daUPFQtZFKLyvm1OSDDRrFAZGcvZ8MqOoU1f+fzSc/nhUXPOo83yvscfaqmrm3OtZHZ+Pqm6/IeG2c2VFuFnncVmkWDWsxQtCxML9tUVJpR4FEz0RDA9mCeeZkSTU6idRQoslMauF9ox6/RazFpRit7hONq2DsUOdPRedM99n99ytGsfee+YEiho8tfzqiyftXIJicaDaG4uQd/hEfzlVStx/+9fwxUXr0QV2Yp/e2B9zmI1377u50UPC+Qsdt09UZtLuU51l9jg9RmRTjI8UbM4tD6BjmeD7Lhi09CM2uoBNNt2CaNtloqpQuSlDwmefM8jTy4rKav7q7zJfvmBuMXR3qtzgWlyeCa4XCakdPPwDknrpkOYVUeHky2g82AAapyZjGhGwRjHXDLefd2T6Nw1gtMumIeaVg8CrJsM9Ia1sdH+mz8IPB3EowJYWbmgTCwoK60WEz2sHYPDg0iyA+DcpfPw4lv7sbCxGU31Hvz8l89rC1qr1/3F1asfYDVtpm7Q3z+0WEZx0a62QbzexjSO9d4SFMGYM0HRTOx9fpsEMLEblTqGtF1AXIzmhkcGdU93zHHNl+6qLWlpusTm8109YDAs2TphlQbDTNvMOXgdVhQxHVQUCi+p/xRpMa8lj9YSA0qcRkyPJBGekJDO25DLpZl5ZAi0DW3bemgjzmH5ObPhaWQMSmM9MhFGV2f3D/7hR587JoX17kkeFUCTbGnJZyQ/CToWpOOoLHOhk0yF4LRjYE8cX/n0LNz1y99j2alzR5pryh7xCgKJPSqmpknfvPEnFzvMVULxWQxLSItP7GJzmmqeSbtUE4tFNlJUxizi6hgrb/HJeHK6L3Y4+nQqtHXPuyemH1/xuXtLzfbiVbLD+cmMRVl5MO3wDQ2ZCHgOriIZZlL4dto4A1OSLB1RypiHi0H1qX42Y/osSIUy2E97mE7rt0kaTM6jqkZBMpbCq5t6KLEGnHlOdcHrV4Qkg8SxQAz79vbeccttV9723rkc6/VRATS7ypwRFmkmwwH09gyhYW4DZLMFO/Z24fOXLsOGzbswp6oxPL+u7Pln1u3+Q+D7+O9+VxeLaivraly48No61mPTeHK6A0PTvAkxk8zmwkPpeHR3JDDdNhAa3rWrY/tBTLe9u2AjrLn0xzWKuWgZ7M4L0wblrAnRXB5M2xDT6S6CX1JMwoGtHVEKfFrOMa6kZBsAl5zEGcUSlpSy/S2Vx56uKEIRmbBZeO9JVBFUv0NAX+ckpoZzqGt05aoqLTFvkSLE0jn38HhMa9vZ9U83XH/R7fzBh7bDRwWwcvbsQPbwGHKDo3jqiWew5nOX4dyLz0Q6exhlXgte3R0PXn1286u7drU/u3btVX9ogTjcObggkUsVHejrmu77yc4RxWAa6egOH4hFg52TiaE32nc/1j9zN/zvyDjvvLVFLtk1C4ppWUHInp0vKPNDGbM3Rs8cJUMDr8TYTEQJmew807eRfBYxNqIbzWY4WeZ0UQJXFklYXUQWh50K23pjGIwwOM8zaCfb7bAkUOtmesb4dNeOIBjxxVtarUG/1xy22yzTkWR6cd/QdPTNtw5+96a/vuLuI/P6sPujeuEbf/hIVXAq07bt2a2+4NQYVwcBZ521EJ+45HzU1jjJdZtHqku9B4a6pzZms8IGj8c72t7uT23b9oPFew91+3fsGdseH39uJsQ4MhG9S+CK89f65ZxYqcHaoomGU0iIzhdEpUkUzWVp1SQm+aWcwvY2hwH2Kj9MJRbkCOIYabFxGv60kxSY1Uw7KqPaquH8cgvOpZ1LaDnsHsygi60bBYHBuUoPbEqhyEEA2RuT6A9mlJS8t9Jv6SkplgM2g9xpslvnjqciawYHJgL7dnRet/bvPqs7sT95HBVAsq/iuDLn5eBkeuWulzdhYoSFbdYkPG4rGhoq6b3qC41NVZrTbQtJonEync4NjI6O9/R3T/T090x2Fgp5kX3irNLKXrZjlAkFQ41EbpI9KZWKZPHSmBo0yoLKTIZZHFOrPIy0WR7aWpuH6imx6SyuYThnRMDOdg67HQVKnJkqvMjLtSKVVsxnIT2ZymHTWJrAUVV1NVbBAFkEC2zsJ8xAnY5OK6HEFr9R+u3sOk/EZlLMRkVxpTStdWBk/Krh8altb2x/85uP3vG3fX8ycu/84KgA6p81furOfzY77TfPdxsw1dOJfTt2IBqLzeSwMj3pTN5oNjLecjLeorrMEGN0EiwXMvpisMwuAg6mq5BYJJLyurVg+sbPTDZ2nXpMcLo8sPsd0IwagkR8gsXsiYQBMcaFWacVaYvMyh19useKZXUmnFNvhZc1tb2hLLaMk7bKvp1LFzFsMRpUGJhnuzJJOMOhXKmaG6vxGH/T2ljebRXz5xsN8unjo4GelGDdu79v6NKu3uEfff+6S/WVToT9+McxASy+4ObL4G1dJwQn0eKMo4LxVZY82+TUFCamxhEJkx3mTct6Y5BGAClKelynkF+SmGUoBgvDCu65ORhmuBw2qp91JnXL0ItmGVCnk8xL6b+jWXpmfj9tsSLHfDWvx3M+xm+1Fpxd60BzkQHTLBa9MhXjJmI4b4RiJhtjZYzJ61Gj4czFUZ+OawvyeXWBy5apKDZk7U6xkBLNrrSmyG6mciODfRN7D4S+vPNA155/ueUvho4ftv/+5VGdiP7xPHv41YCcah82Olt29I6iPXoIRbYsSkucaJ3HSj7BUNNUE/be6ewKo1NKp5FZky55rLDxrrjug9V9NvWQZo8lwhibYi04I5P21/tZbGSknSRhKQIW5sMuAUVlCpoaLGht8aCmzMY8JYe3RtN4ZE8W7UmuFWE9RDIrMNoZcjIbzHK5g5cSN0fMYBlT2tYSCRUeq2w1KwY9PexgyjnCgvsk68W2TARLK6zFSA7kPirwdJyOKYH6h9998KVbg6Hc9zau34Tp6UkYsgFo8RAr+wRID1x1QpTx10yLxTuSSKs2808nu0UWbIUC70yj16QnKvBxqVRhmYy0mQ/A5XOhst6Hmtl+1M52osxpYed9HrumAnh9NIOOgICgaELeYqMjI2Jmnpv20aJl0CxnsMJpwGIG400emYQqz0sHlORF9rMhbWckg9GMCQmGMrlgFp5oHF9a5kNwvPuus89e+A39/j6KcUwJ1E/+2q4D2qzZc/CN6y5H21s7seONNoTYb5dNZpBldUDVWyXIzelLUvU2Uz0xm+mwYmHaQG6NZPNMAM1wgQ7IBl+pD6U1RaipLyGV7oeN1j7JxqD+6TBe7ghg78AIupj6TdMRCHorh5XunwV0XUUN9KblVP2lTmC5m33TbjuKaSPNDIbzzHl72Yj+JjOOtoSIPtZe4hkP0gTREEvAzRBGb+/t6oqhrsp6znnnfcu6ceMdM9TXnwvi+wLY2Fgy+82uYex+K4bVc8tx/fWzWLLJIx6IY3IigEg8hliSS7HoODSqsM4w65LmcvrgclvgL2ZLWUkxXztn3s8RrPFIDIwcsH7rYfSM5zDIVCrMuC5MykmgFEl0MIqJ3VdEzUQGrJrB8kJPAkuLLWjw8sEQtEnZiD16Tw1BNY3FsIc0flsIGGa9JUGOMUUJlKOs8dJLW9iRqjCwNnNZwK6DITTXOpouWbNk4caNeP3PBU///fsC2HFoSFl16kL87oX9+LentnESCZQ6JT5FB0ory+ErK0Epb9rCRnC9sG1QdPvHtIrkZZJS2jeaws6OfUzQUxifYvoWoy3kEoUM1UwFVdtI0Gj/9P4WJlMUYsZtzJdrqKoLKo1oJblZ4RGQYdDToSr4JaVzOF5AjgsOnaPDWnlgbKRvPFOx3XcaZJ8TGRKgAh2dif3QEo8ZEtAOc5elNWUJYiSiIhYokubUVl3OiX4MAHZPtrmqcp/6wkVzsP7FGPpoXIbZTzc0OAK10EErpzdFMnDVYximWjO9e7SJb5P2DF2kt1tyuQCEqkwbyE8KTAkLBaqm3oWgL6Cmq6gpNqCxzoW5pJxmClMWhd1AAnayt/nBHgGDWRbhSYwW5aJwB3sS/on+l4Oj4w8Ndu7p8SxZtUkZNnvTxdVvdzgQMZEPSWaLhkgA2QfMXhsJWTq0OM1Px54gFp1mueyzn73h7x977K6ZHF6XpOMd7yuBuYmRJ/ceGPpWNOb0XnjGPASafOja1cnawhRi9HCq7mWZWpES4fVJEbFzAMxRCwRVYEiT1R8/uUyF3lOhhzZ7WCPx2lBZ7EN1NT1tOdMxVgvzBHgqqaGL3QzrDmbQn9SbV7gWhCCXSQk0Jbvhjk52pqeGNkz1dTz+8sbH247c8Cda520ujQ5e2ZOlM7Oy35ofCDQnGs2FLoECPXWeDYUq55ZTRRzaH8CiBaUNy5YsXv7YY9hw5DzHu39fANP7H+9Nuyr+ccTc+q+P902iQU6w4laHMxY08cHSQ4ZiiFJKUumcvniIKsgF0pQ0K+M+A8MNu81GwDxs4maGwff0FCzPlUeJRIarznN46WACA6EIBqJ5hHVvS9vndogoZxo2NzeVN6Umu4XY4LbI9OH/WPeb9VQ5fvk9Izw2uKHCYruyZ4LLJDzVrBMzrGL/m0AA9W78PKuRejO6fp2VWjJF5xecqkRFWfkneao/G8D3DWP0ua6knRw+///9FN7q65PJNHLDozCkJxnEsrvT7WJm4IOZNtBMwPQeP5ORkshePZVLsXK5AmJpDfybCKx3ZJDICIgwI4nTnqUZyjCgg9slodhWQLHC5VwyraQ61S5nQ5tSUyMvtv32od30DX8Emj6vI6OmZn7NKWecvfuV/gpXwVk1E7jrXLeBYCkE0MCNlUvooaODNtbFZvZlp1Vh4Upx+N57Hl3wxPqfTB851/Hs31cC9RNuZrRyb3XTTc9k+vuT1uy3gj6hOBRys39Pz0oiKGTH6RAkxisEkHuZIYxe9y0wLtSDal2dNYKlB94mZhhOgl3Gqr/TmmCEEohY5WSvlAu1hccmt/aPDOzo2PGK3pVFu/DhRn//noEFp5/xRpUzdUEX6TfF6qLy6wEu1VjP0t4xI5wQ1Vj/qx8yujvGsXh5Q8Wq8xcsf2I9fv/hrnT0b30ggPrPvnrfV/Wq/B0/+beHnx4bnfwMWduzokljazhs9CTjJtJc/JQT0wdDmpwsaprZKIomelOFJDBLx1OMbkZcbmFYUuNdajo8EBzvGu7rO9BzaO/eQf6MinXcQ4sEJp6u8nov6BqL0peRzqdToxJz09ccc2ENY1TdxOR0Z0IzE5oEpgY1hln+K3jVPwvAD1Tho92Wzjzf8+BTtXE1UTs5MOxUk5qFf55EoVNJByZiA5TFlM/vEJ12gZleIO4xTox/Y+1jRzyefk3ezkc3yspam5euXr1rS28pQz/HTLMl9YBqXKAK68vC3j42aSQbmBU5mEsvnF+N0z9lHfvVv//7gieeuHPieGdzXAAeuZh5+RcX11/0mcskj2vcaFRSDAZzbNPI5Lh6JZdJykreavAZrV6DlixThJyP7XzlTcbpiumDb1x/z/e+/cqR83wEe/myNde8OqieckbPKINthlK6QZEpfTqA4gyQBJN2kXQG7aEBpSQurvlWK3qmd179tS//5W+Odw4fSoWPcXIBieCtY+2BS/QKl8xgmMEeuSu964C1lALTOhaxAyTqcnpjOElPLoWBsWIwNrBve98xznm8b6uT0+MbPBUNZwxYKHtUUz0E0r0xtZd2UA+q6UloBxlT808GaAglkpjoSqB8bskafuO4AaT1P85hrGiQbeXfzwREY3Z4EuroKLKjk8jQS6ujY9DGJ7lNQB0bRmE8gPTIJKqcaf5NmOGnN/zy5/cf51WP/TPFnOFf8bh21F4mZhRytnRmAps3mR6xFKCwKZPHNMQasyWNNlLNMztJqjhlgb/U5nL+eseO7e/r7Y91Yd1hHdeQrbbLkHc4jPEw158xvNFXQWZILDDN0khz5ZNJ5NIphjI5iMk4VSmJ+nIuUQ0OPXxcF/yAHw13te9PJyYOlDq5mmFeIyI1JQiX+RAigRFiG1uIJYIgtwCPJ0q9GCP7vWtCRWhcca9YsezCDzj9MT8+XhUmwev6NCyVUPl3DgTS7QrjPz2Vm1lpRE3Os4teX1kpM/FPcZVlkZOeI3/o4JvPrNt8zNn8eR+kQqND63yujvmVK1YgXz1nZpG1rsIaWSOFByYaF5mORKZLVpgrZ0YSeG4yhuV1lk+t5Z+R4vahq3FHpnpcAJY3Np5j8hQtluscEFivkFmAN7C/uaA3+5GRIVEIgfzdTFxIg86PYA92Ijg0eOfExMRHQiMduYF37wOB4KNS786vz9u1rkiTTyfNxeyEdldgdsJnCq6y4V6FSScvyPqIPjI/41H0dB1ern3ne6fgh7ftfvf5PszxcQG4eOFCo9/j78pjiPa4EBfyUl7KMPgTJK4BJKsZI2tKtyKx8Y+Qkh8WjPlC5ilXyRUPPou7Psy8jus7Q0PdPQaT9YtlB7fdWkuFFSSzviynwE6SAklwFh1k9tIySycjzHVfzNrzomQUpJqqmmnFUndc/oD3d1xDt52skc2IvB5kHxH9GZ/H1/rn+qafX3/4+vGROJCH/+tDZy6KnD6PklENqsBVOXQfQp41OfK0BoOW52POkS3iQjOLZGJlZ7y3nb0oJ8dJBE4i8H8Ngf8CB3QmXCudiNcAAAAASUVORK5CYII=';

    return `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, sans-serif;
      background: #0B0B10;
      height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      color: #fff;
      -webkit-app-region: drag;
      user-select: none;
      border-radius: 16px;
      overflow: hidden;
    }
    
    .container {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 32px;
    }
    
    .logo-wrapper {
      position: relative;
      width: 72px;
      height: 72px;
    }
    
    .logo {
      width: 72px;
      height: 72px;
      border-radius: 16px;
      animation: breathe 3s ease-in-out infinite;
    }
    
    .logo-glow {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      width: 72px;
      height: 72px;
      border-radius: 16px;
      background: radial-gradient(circle, rgba(59, 130, 246, 0.15) 0%, transparent 70%);
      animation: glow 3s ease-in-out infinite;
      pointer-events: none;
    }
    
    @keyframes breathe {
      0%, 100% { 
        transform: scale(1); 
        opacity: 1; 
      }
      50% { 
        transform: scale(1.02); 
        opacity: 0.95; 
      }
    }
    
    @keyframes glow {
      0%, 100% { 
        transform: translate(-50%, -50%) scale(1);
        opacity: 0.6;
      }
      50% { 
        transform: translate(-50%, -50%) scale(1.3);
        opacity: 0.3;
      }
    }
    
    .content {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 24px;
    }
    
    .tagline {
      font-size: 13px;
      font-weight: 500;
      letter-spacing: 0.5px;
      color: rgba(255, 255, 255, 0.5);
    }
    
    .loader-container {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
      width: 200px;
    }
    
    .loader {
      width: 100%;
      height: 2px;
      background: rgba(255, 255, 255, 0.06);
      border-radius: 1px;
      overflow: hidden;
      position: relative;
    }
    
    .loader-bar {
      position: absolute;
      height: 100%;
      width: 40%;
      background: linear-gradient(90deg, 
        transparent 0%, 
        rgba(255, 255, 255, 0.4) 50%, 
        transparent 100%
      );
      border-radius: 1px;
      animation: loading 1.8s cubic-bezier(0.4, 0, 0.2, 1) infinite;
    }
    
    @keyframes loading {
      0% { 
        left: -40%; 
        opacity: 0;
      }
      20% {
        opacity: 1;
      }
      80% {
        opacity: 1;
      }
      100% { 
        left: 100%; 
        opacity: 0;
      }
    }
    
    #message {
      font-size: 12px;
      font-weight: 400;
      color: rgba(255, 255, 255, 0.35);
      letter-spacing: 0.3px;
      min-height: 16px;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="logo-wrapper">
      <div class="logo-glow"></div>
      <img class="logo" src="data:image/png;base64,${logoBase64}" alt="Logo" />
    </div>
    <div class="content">
      <div class="tagline">火山剧工坊，让你拥有无限可能</div>
      <div class="loader-container">
        <div class="loader">
          <div class="loader-bar"></div>
        </div>
        <div id="message">正在启动...</div>
      </div>
    </div>
  </div>
</body>
</html>
    `.trim();
  }
}
