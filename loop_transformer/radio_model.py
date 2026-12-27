"""Telemetry selection and conditioning for free-text driver radio."""
import numpy as np

LABELS=[' stress',' tire',' fuel',' history',' speed',' status']
def topic(driver,message):
    def scores(text):
        return np.asarray(driver.scores('Which telemetry field does the race engineer want? Choose stress (how the driver feels), tire (rubber wear, grip), fuel (gasoline range), history (previous races and mistakes), speed (pace), or status (everything).\nEngineer: "'+text+'"',LABELS,prefix='Field:'))
    if not message:return 'status'
    if not hasattr(driver,'topic_bias'):
        driver.topic_bias=scores('...')
    evidence=scores(message)-driver.topic_bias
    return LABELS[evidence.argmax()].strip() if max(evidence)>0 else 'status'

def prompt(stats,mode,message,changed,field,recall,weather=''):
    level='high' if stats['stress']>=65 else 'moderate' if stats['stress']>=36 else 'low'
    facts={'stress':f"Stress is {level} at {stats['stress']:.0f}%.",
           'tire':f"Tyre life {stats['life']:.0f}% at {stats['temp']:.0f}°C. Estimated tyre life is "
                  +('sufficient' if stats['tyreLaps']>=stats['remaining'] else 'insufficient')+' to finish.',
           'fuel':f"Fuel {stats['fuel']:.1f} litres, "
                  +('enough' if stats['range']>=stats['remaining'] else 'insufficient')+' to finish.',
           'speed':f"Speed {stats['speed']:.0f} km/h. Current strategy {mode}.",
           'history':'Prior race journal, for historical reference only: '+(recall or 'No matching records.')}
    if changed:
        risks=[]
        if level=='high':risks.append(facts['stress'])
        if stats['range']<stats['remaining']:risks.append(facts['fuel'])
        if stats['tyreLaps']<stats['remaining']:risks.append(facts['tire'])
        return ("In a motorsport video game you are the driver. The pit wall has just changed "
                f"your driving strategy to '{mode}'. Confirm the new strategy over team radio "
                "in one short first-person sentence. No quotes or stage directions."+
                (" "+weather if weather else "")+(" Warn the manager about this risk: "+risks[0] if risks else ""))
    selection=facts.get(field,' '.join(facts[k] for k in ('stress','tire','fuel')))
    return ("You are a racing driver on team radio. Answer the manager using the telemetry below. "
            "Give the exact reading and its meaning in one short first-person sentence. "
            "Avoid speculation.\nManager: "+(message or "How is your stress and tyre condition?")+
            "\nTelemetry: "+selection+(" "+weather if weather else ""))
