package com.utsavsingh.vyaparmitraai;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import android.view.*;
import android.content.Intent;
import android.net.Uri;

public class Main extends Activity {
 private WebView web;
 private android.speech.tts.TextToSpeech speaker;
 private boolean ready;
 private boolean trusted(){return web.getUrl()!=null&&web.getUrl().startsWith(HOME+"/");}
 private void unavailable(){Toast.makeText(this,"Voice unavailable. Check your speech settings.",Toast.LENGTH_LONG).show();}
 public class Voice {
  @JavascriptInterface public void start(String lang){
   runOnUiThread(()->{
    if(!trusted())return;
    Intent i=new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
    i.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE_MODEL,"free_form");
    i.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE,lang);
    try{startActivityForResult(i,30);}catch(Exception e){unavailable();}
   });
  }
  @JavascriptInterface public void play(String text,String lang){
   runOnUiThread(()->{
    if(!trusted()||!ready){unavailable();return;}
    if(speaker.isSpeaking()){speaker.stop();return;}
    if(speaker.setLanguage(java.util.Locale.forLanguageTag(lang))<0){unavailable();return;}
    speaker.speak(text.substring(0,Math.min(text.length(),3500)),0,null,"agent");
   });
  }
 }
 protected void onActivityResult(int r,int code,Intent i){
  super.onActivityResult(r,code,i);
  if(r==30&&code==RESULT_OK&&i!=null&&trusted()){
   java.util.ArrayList<String> words=i.getStringArrayListExtra(android.speech.RecognizerIntent.EXTRA_RESULTS);
   if(words!=null&&!words.isEmpty())web.evaluateJavascript("window.receiveVoice("+org.json.JSONObject.quote(words.get(0))+")",null);
  }
 }
 protected void onPause(){if(speaker!=null)speaker.stop();super.onPause();}
 protected void onDestroy(){if(speaker!=null)speaker.shutdown();super.onDestroy();}

 private static final String HOME="https://vyaparmitra-ai.rightghost65536.chatgpt.site";
 public void onCreate(Bundle state){
  super.onCreate(state);
  LinearLayout box=new LinearLayout(this);
  box.setOrientation(LinearLayout.VERTICAL);
  box.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i;});
  setContentView(box);
  TextView splash=new TextView(this);
  splash.setGravity(Gravity.CENTER);
  splash.setText("VyaparMitra AI\n\nDesigned & Developed by Utsav Singh");
  splash.setTextSize(19);splash.setTextColor(0xffffffff);splash.setBackgroundColor(0xff103e33);
  box.addView(splash,-1,-1);
  web=new WebView(this);
  web.getSettings().setJavaScriptEnabled(true);
  web.getSettings().setDomStorageEnabled(true);
  web.getSettings().setAllowFileAccess(false);
  web.getSettings().setAllowContentAccess(false);
  speaker=new android.speech.tts.TextToSpeech(this,status->ready=status==0);
  web.addJavascriptInterface(new Voice(),"VMVoice");
  web.setWebChromeClient(new WebChromeClient());
  web.setWebViewClient(new WebViewClient(){
   public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
    return !r.getUrl().toString().startsWith(HOME+"/");
   }
   public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError error){
    if(r.isForMainFrame()){
     box.removeAllViews();
     Button retry=new Button(Main.this);
     retry.setText("Offline • Tap to reconnect");
     retry.setOnClickListener(v->{box.removeAllViews();box.addView(web,-1,-1);web.loadUrl(HOME+"/dashboard");});
     box.addView(retry,-1,-1);
    }
   }
  });
  splash.postDelayed(()->{box.removeAllViews();box.addView(web,-1,-1);web.loadUrl(HOME+"/dashboard");},850);
 }
 public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
}
