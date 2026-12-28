"""Telemetry selection and conditioning for free-text driver radio."""
import numpy as np

LABELS=[' stress',' tire',' fuel',' history',' speed',' damage',' traffic',' weather',' status']
def topic_scores(driver,text):
    return np.asarray(driver.scores('Which telemetry field does the race engineer want? Choose stress (how the driver feels), tire (rubber wear, grip), fuel (gasoline range), history (previous races and mistakes), speed (pace), damage (engine or wheel condition), traffic (gap to rivals), weather (rain), or status (everything).\nEngineer: "'+text+'"',LABELS,prefix='Field:'))

def topic(driver,message):
    if not message:return 'status'
    if not hasattr(driver,'topic_bias'):
        driver.topic_bias=topic_scores(driver,'...')
    evidence=topic_scores(driver,message)-driver.topic_bias
    return LABELS[evidence.argmax()].strip() if max(evidence)>0 else 'status'

def prompt(stats,mode,message,changed,field,recall,weather='',condition=None,lang='en'):
    # The player reads Chinese: only the answer changes, the readings and the question stay as they are.
    answer=' Answer in Simplified Chinese only, in at most 30 characters. Keep units such as km/h, % and °C.' if lang=='zh' else ''
    names={'Push':'进攻','Balanced':'均衡','Save fuel':'省油','Protect tyres':'保胎','Slow down':'慢一点'}
    if answer and changed:answer+=f" The strategy is called '{names.get(mode,mode)}'."

    level='high' if stats['stress']>=65 else 'moderate' if stats['stress']>=36 else 'low'
    facts={'stress':f"Stress is {level} at {stats['stress']:.0f}%.",
           'tire':f"Tyre life {stats['life']:.0f}% at {stats['temp']:.0f}°C. Estimated tyre life is "
                  +('sufficient' if stats['tyreLaps']>=stats['remaining'] else 'insufficient')+' to finish.',
           'fuel':f"Fuel {stats['fuel']:.1f} litres, "
                  +('enough' if stats['range']>=stats['remaining'] else 'insufficient')+' to finish.',
           'speed':f"Speed {stats['speed']:.0f} km/h. Current strategy {mode}.",
           'history':'Prior race journal, for historical reference only: '+(recall or 'No matching records.')}
    if condition:
        c=condition
        facts['traffic']=f"Nearest car ahead on track is {c['gap']} metres away." if c["gap"] is not None else "No other active cars."
        facts['damage']=(f"Engine health {c['engine']}%. Detached components {c['lost']}. "
                         f"Rear wheel misalignment detected: {c['crooked']}.")
        facts['weather']=weather
        if field=='stress':
            sources=sorted(c['workload'].items(),key=lambda item:-item[1])
            if sources[0][1]>1:
                facts['stress']+=" Main contributor to my stress: "+sources[0][0]+"."
        if field=='tire':
            facts['tire']+=f" {c['compound']} tyres. FL, FR, RL, RR temperatures in °C: {c['tyres']}. Life in %: {c['life']}."
    if changed:
        risks=[]
        if condition and (condition['crooked'] or condition['lost'] or condition['engine']<95):risks.append(facts['damage'])
        if level=='high':risks.append(facts['stress'])
        if stats['range']<stats['remaining']:risks.append(facts['fuel'])
        if stats['tyreLaps']<stats['remaining']:risks.append(facts['tire'])
        return ("In a motorsport video game you are the driver. The pit wall has just changed "
                f"your driving strategy to '{mode}'. Confirm the new strategy over team radio "
                "in one short first-person sentence. No quotes or stage directions."+answer+
                (" "+weather if weather else "")+(" Warn the manager about this risk: "+risks[0] if risks else ""))
    if field in ('weather','stress','traffic','history') and condition:weather=''
    selection=facts.get(field,' '.join(facts[k] for k in ('stress','tire','fuel')))
    return ("You are a racing driver on team radio. Answer the manager using the telemetry below. "
            "Give the exact reading in one first-person sentence under 15 words. "
            "Avoid speculation."+answer+"\nManager: "+(message or "How is your stress and tyre condition?")+
            "\nTelemetry: "+selection+(" "+weather if weather else ""))
